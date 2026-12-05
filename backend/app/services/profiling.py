"""Inspección preliminar acotada; nunca altera ni combina los originales."""
import csv
import io
import json
import math
import re
import statistics
from collections import Counter
from datetime import date, datetime
from pathlib import PurePath

from fastapi import HTTPException

from app.core.config import Settings

# Aviso de la vista Datos. No se envía al proveedor: los tipos ya se deducen de los valores y
# repetirlo en cada respuesta hacía que el asistente presentara su análisis como provisional.
TYPE_DISCLAIMER = 'Los tipos estadísticos y semánticos son hipótesis, no decisiones metodológicas. No se han corregido faltantes ni duplicados.'

MIMES = {'csv': 'text/csv', 'xlsx': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
         'json': 'application/json', 'pdf': 'application/pdf',
         'docx': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'}
SENSITIVE = re.compile(r'(^id$|_id$|^id_|nombre|name|apellido|correo|email|tel[eé]fono|phone|dni|documento|password|contrase[ñn]a|direcci[oó]n)', re.I)


def invalid(message):
    raise HTTPException(422, message)


def safe_name(name):
    name = name.replace('\\', '/').split('/')[-1]
    return re.sub(r'[^a-zA-Z0-9._-]', '_', name)[-120:] or 'archivo'


def clean(value):
    if value is None or value == '':
        return None
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if isinstance(value, str):
        if len(value) > 2000:
            invalid('Una celda supera los 2000 caracteres permitidos para la inspección preliminar.')
        return value.strip() or None
    if not isinstance(value, (str, int, float, bool)):
        invalid('El JSON debe contener valores escalares, sin objetos ni arrays anidados.')
    return value


def numeric(value):
    if isinstance(value, bool) or value is None:
        return None
    try:
        result = float(value)
        return result if math.isfinite(result) else None
    except (ValueError, TypeError, OverflowError):
        return None


def temporal_value(value):
    if not re.match(r'^\d{4}-\d{2}-\d{2}(?:T.*)?$', str(value)):
        return False
    try:
        datetime.fromisoformat(str(value))
        return True
    except ValueError:
        return False


IDENTIFIER_NAME = re.compile(r'(?:^|[\s_.-])[Ii][Dd](?:$|[\s_.-])|^id[A-Z]|[a-z]Id$|(?i:identificador|c[oó]digo|dni)')
# Códigos habituales: pocos enteros no negativos hasta 10 (sexo 1/2, grupo 1-3, escala 1-5).
CODE_MAX = 10
# Puntajes de instrumentos: si son intervalo u ordinales es una decisión metodológica, no de los datos.
SCALE_NAME = re.compile(r'(?i)puntaje|puntuaci[oó]n|score|escala|likert|[ií]tem')


def row_index(original, numbers):
    """Un entero consecutivo por fila en el orden del archivo es un índice de registros, no una medida."""
    return (numbers is not None and len(original) >= 20 and None not in original
            and all(v.is_integer() for v in numbers)
            and all(b - a == 1 for a, b in zip(numbers, numbers[1:])))


def plain(value):
    return str(int(value)) if float(value).is_integer() else f'{value:.6g}'


def numeric_evidence_for(numbers, unique, measurement, scale=False):
    """Tipo estadístico deducible de los valores; solo los enteros cortos quedan ambiguos."""
    low, high = min(numbers), max(numbers)
    integers = all(v.is_integer() for v in numbers)
    span = f'{unique} valores {"enteros" if integers else "distintos"} entre {plain(low)} y {plain(high)}'
    if measurement:
        return 'quantitative', f'{span}; el nombre indica una unidad de medida.'
    if unique > 12:
        return 'quantitative', f'{span}: más de 12 valores distintos, compatible con una medida cuantitativa.'
    if unique < 2:
        return 'categorical_or_ordinal', f'Un único valor ({plain(low)}): constante, sin variación que analizar.'
    if not integers and unique >= 3:
        return 'quantitative', f'{span}, con decimales: los códigos de categoría son enteros.'
    if scale and integers:
        return 'categorical_or_ordinal', f'{span}: el nombre indica el puntaje de un instrumento; los datos no deciden si es una escala ordinal o una medida cuantitativa.'
    code_like = integers and low >= 0 and high <= CODE_MAX
    dense = integers and unique >= 3 and unique / (high - low + 1) >= 0.5
    if dense and not code_like:
        return 'quantitative', f'{span}, consecutivos y fuera del rango habitual de códigos (0-{CODE_MAX}): compatible con una medida discreta.'
    return 'categorical_or_ordinal', f'{span}: pueden ser códigos de categoría, una escala ordinal o una medida discreta; los datos no lo deciden.'


def significant(value):
    return float(f'{value:.6g}')


def numeric_summary(numbers):
    """Cuartiles, asimetría y atípicos 1.5 RIC del perfil preliminar; no sustituye al motor."""
    ordered = sorted(numbers)
    n = len(ordered)
    if n < 2:
        return None
    q1, median, q3 = statistics.quantiles(ordered, n=4, method='inclusive')
    low, high = q1 - 1.5 * (q3 - q1), q3 + 1.5 * (q3 - q1)
    summary = {'median': significant(median), 'q1': significant(q1), 'q3': significant(q3),
               'outliers_iqr': sum(v < low or v > high for v in ordered),
               'integers': all(v.is_integer() for v in ordered)}
    mean = statistics.fmean(ordered)
    m2 = sum((v - mean) ** 2 for v in ordered) / n
    if n >= 3 and m2 > 0:
        m3 = sum((v - mean) ** 3 for v in ordered) / n
        # Coeficiente ajustado de Fisher-Pearson, el mismo criterio que el descriptor de histogramas.
        summary['skewness'] = significant(m3 / m2 ** 1.5 * math.sqrt(n * (n - 1)) / (n - 2))
    return summary


def identifier_structure(name, values, rows):
    """Repeticiones de un identificador: evidencia de datos, no confirmación del diseño de muestreo."""
    present = [v for v in values if v is not None and str(v).strip()]
    distinct = len({str(v).strip() for v in present})
    repeated = distinct < len(present)
    detail = (f'«{name}» tiene {distinct} identificadores distintos en {len(present)} filas: '
              + ('algunas unidades aparecen varias veces (posible medida repetida o agrupación).' if repeated
                 else 'no se detectan repeticiones de la misma unidad.'))
    return {'identifier': name, 'rows': rows, 'rows_with_identifier': len(present),
            'distinct_identifiers': distinct, 'repeated': repeated, 'evidence': detail}


def unit_structure(headers, rows, columns):
    return [identifier_structure(headers[i], [r[i] for r in rows], len(rows))
            for i, column in enumerate(columns)
            if column['possible_identifier'] and not column['possible_temporal'] and column['missing'] < len(rows)]


def table_profile(headers, records, settings, source='native'):
    if not headers or len(headers) > settings.max_columns:
        invalid(f'La tabla debe tener entre 1 y {settings.max_columns} columnas.')
    headers = [str(h).strip() if h is not None else '' for h in headers]
    if any(not h or len(h) > 240 for h in headers) or len(set(headers)) != len(headers):
        invalid('Las columnas deben tener nombres únicos, no vacíos y de hasta 240 caracteres.')
    rows = []
    origins = [set() for _ in headers]
    for record in records:
        if len(rows) >= settings.max_rows:
            invalid(f'La tabla supera el límite preliminar de {settings.max_rows} filas. Divide el archivo.')
        if len(record) != len(headers):
            invalid('Hay filas con un número de celdas diferente al encabezado.')
        cleaned = [clean(value) for value in record]
        for index, value in enumerate(record):
            if cleaned[index] is not None:
                origins[index].add('native_temporal' if isinstance(value, (date, datetime)) else 'native_boolean' if isinstance(value, bool)
                                   else 'native_numeric' if isinstance(value, (int, float)) else 'native_text')
        rows.append(cleaned)
    if not rows:
        invalid('La tabla no contiene registros.')
    columns = []
    marker_tokens = {v.strip().casefold() for v in settings.missing_value_markers.split(',') if v.strip()}
    for i, name in enumerate(headers):
        original = [r[i] for r in rows]
        present = [v for v in original if v is not None]
        explicit_tokens = {v.casefold() for v in settings.missing_value_overrides.get(name, [])}
        candidates = Counter(v for v in present if isinstance(v, str) and v.casefold() in marker_tokens | explicit_tokens)
        ordinary = [v for v in present if not (isinstance(v, str) and v in candidates)]
        numeric_evidence = len(ordinary) >= 2 and all(numeric(v) is not None for v in ordinary)
        # Solo inferir ausencia en columnas por lo demás numéricas. En texto, NA se conserva.
        inferred_tokens = {v for v in candidates if numeric_evidence or v.casefold() in explicit_tokens}
        values = [v for v in present if v not in inferred_tokens]
        ambiguous = {v: count for v, count in candidates.items() if v not in inferred_tokens}
        inferred_missing = sum(candidates[v] for v in inferred_tokens)
        counts = Counter((type(v).__name__, str(v)) for v in values)
        unique = len(counts)
        numbers = [numeric(v) for v in values]
        is_number = bool(values) and all(v is not None for v in numbers)
        year = bool(values) and bool(re.search(r'(^|_)(year|año|anio)(_|$)', name, re.I)) and is_number and all(v.is_integer() and 1000 <= v <= 3000 for v in numbers)
        temporal = year or (bool(values) and all(temporal_value(v) for v in values))
        identifier = bool(values) and (bool(IDENTIFIER_NAME.search(name)) or
            all(re.fullmatch(r'[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}', str(v), re.I) for v in values) or
            row_index(original, numbers if is_number else None))
        physical = 'empty' if not values else 'boolean' if all(isinstance(v, bool) for v in values) else 'numeric' if is_number else 'text'
        mixed = bool(values) and any(numeric(v) is not None for v in values) and not is_number
        measurement = bool(re.search(r'(_mm|_cm|_kg|_g|length|depth|mass|longitud|masa|peso)(_|$)', name, re.I))
        scale = bool(SCALE_NAME.search(name))
        evidence = numeric_evidence_for(numbers, unique, measurement, scale) if is_number and not identifier and not temporal else None
        statistical = ('identifier' if identifier else 'temporal' if temporal else 'unknown' if not values else 'mixed' if mixed
                       else evidence[0] if evidence else 'categorical_or_ordinal' if unique <= 12 else 'categorical')
        column = {'name': name, 'physical_type': physical, 'statistical_type': statistical,
                  'source_representation': 'csv_text' if source == 'csv' else next(iter(origins[i])) if len(origins[i]) == 1 else 'native_mixed' if origins[i] else 'empty',
                  'inferred_type': 'mixed' if mixed else physical,
                  'semantic_hint': 'Identificador probable; confirmar su significado.' if identifier else 'Significado por confirmar con el usuario.',
                  'missing': len(rows) - len(values), 'unique': unique, 'possible_identifier': identifier,
                  'missing_confirmed': len(rows) - len(present), 'missing_inferred': inferred_missing,
                  'ambiguous_missing': ambiguous, 'missing_markers': dict(candidates),
                  'warnings': ([f'{name}: se interpretaron {inferred_missing} marcadores como ausencia para el perfil, sin modificar el original.'] if inferred_missing else [])
                              + ([f'{name}: {sum(ambiguous.values())} cadenas podrían indicar ausencia o categorías legítimas; se conservan hasta confirmar su significado.'] if ambiguous else [])
                              + ([f'{name}: mezcla números y texto no interpretable como número; no se convirtió ni descartó ese texto.'] if mixed else []),
                  'possible_temporal': temporal, 'sensitive': bool(SENSITIVE.search(name)),
                  'type_evidence': evidence[1] if evidence else None,
                  'distribution': [{'value': value[:120], 'count': count} for (_, value), count in counts.most_common(5)]}
        if unique <= 20 and not column['sensitive'] and not identifier:
            column['levels'] = [{'value': value, 'count': count} for (_, value), count in counts.items()]
        if is_number:
            column.update(min=min(numbers), max=max(numbers), mean=statistics.fmean(numbers))
            if not identifier and not temporal:
                column['numeric_summary'] = numeric_summary(numbers)
        elif temporal:
            column.update(min=min(str(v) for v in values), max=max(str(v) for v in values))
        columns.append(column)
    return {'profile_version': 2, 'row_count': len(rows), 'column_count': len(headers), 'columns': columns,
            'missing_count': sum(c['missing'] for c in columns),
            'ambiguous_missing_count': sum(sum(c['ambiguous_missing'].values()) for c in columns),
            'duplicate_rows': len(rows) - len({tuple((type(v).__name__, str(v)) for v in r) for r in rows}),
            'numeric_variables': [c['name'] for c in columns if c['physical_type'] == 'numeric' and not c['possible_identifier'] and not c['possible_temporal']],
            'categorical_variables': [c['name'] for c in columns if c['statistical_type'] in ('categorical', 'categorical_or_ordinal')],
            'possible_identifiers': [c['name'] for c in columns if c['possible_identifier']],
            'possible_temporal_variables': [c['name'] for c in columns if c['possible_temporal']],
            'unit_structure': unit_structure(headers, rows, columns),
            'samples': [dict(zip(headers, r)) for r in rows[:3]]}


def inspect_file(name: str, data: bytes, role: str, settings: Settings, sheet: str | None = None, header_rows=None):
    return _inspect_file(name, data, role, settings, sheet, header_rows)


def _inspect_file(name: str, data: bytes, role: str, settings: Settings, sheet: str | None = None, header_rows=None):
    if not data:
        invalid('El archivo está vacío.')
    if len(data) > settings.max_file_bytes:
        raise HTTPException(413, f'El archivo supera el límite de {settings.max_file_bytes // 1048576} MB.')
    extension = PurePath(name).suffix.lower().lstrip('.')
    if extension == 'doc':
        invalid('El formato Word antiguo .doc no se interpreta. Convierte el documento a .docx o PDF.')
    if role not in ('instrument', 'dataset') or extension not in MIMES or (role == 'instrument') != (extension in ('pdf', 'docx')):
        invalid('Usa CSV, XLSX o JSON para datasets, y PDF o DOCX para instrumentos.')
    try:
        if extension in ('pdf', 'docx'):
            from app.services.instruments import extract_instrument
            return extract_instrument(extension, data, settings)
        if extension == 'xlsx':
            from app.services.workbook import inspect_workbook
            return inspect_workbook(data, settings, sheet, header_rows)
        else:
            try:
                text = data.decode('utf-8-sig')
            except UnicodeDecodeError:
                invalid('No se pudo leer la codificación. Guarda el archivo como UTF-8 o UTF-8 con BOM.')
            if extension == 'csv':
                try:
                    delimiter = csv.Sniffer().sniff(text[:16000], delimiters=',;\t').delimiter
                except csv.Error:
                    delimiter = ';' if text.splitlines()[0].count(';') > text.splitlines()[0].count(',') else ','
                iterator = csv.reader(io.StringIO(text), delimiter=delimiter, strict=True)
                headers = next(iterator, [])
                profile = table_profile(headers, iterator, settings, 'csv')
                names, selected = ['tabla'], 'tabla'
            else:
                records = json.loads(text, parse_constant=lambda x: invalid('El JSON contiene valores no finitos.'))
                if not isinstance(records, list) or not records or not all(isinstance(r, dict) for r in records):
                    invalid('El JSON debe ser un array no vacío de objetos tabulares.')
                if len(records) > settings.max_rows:
                    invalid(f'El JSON supera {settings.max_rows} filas.')
                headers = list(dict.fromkeys(k for record in records for k in record))
                profile = table_profile(headers, ([record.get(h) for h in headers] for record in records), settings, 'json')
                names, selected = ['tabla'], 'tabla'
        return {'file_type': extension, 'sheets': names, 'selected_sheet': selected,
                'needs_sheet_selection': False, 'profile': profile,
                'warnings': [TYPE_DISCLAIMER]
                            + [warning for column in profile['columns'] for warning in column['warnings']]}
    except HTTPException:
        raise
    except Exception:
        invalid('No se pudo interpretar el archivo. Comprueba su formato, estructura y límites.')
