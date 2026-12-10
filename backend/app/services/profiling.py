"""Inspección preliminar acotada; nunca altera ni combina los originales."""
import bisect
import heapq
import itertools
import math
import os
import re
from collections import Counter
from datetime import date, datetime

from fastapi import HTTPException

from app.core.config import Settings
from app.services.columnar import TYPE_NAMES
from app.services.correction_functions import is_declared
from app.services.formats import (
    DATASETS,
    INSTRUMENTS,
    STATISTICAL,
    WORKBOOKS,
    check_format,
)
from app.services.text_tables import Unreadable

# Aviso de la vista Datos. No se envía al proveedor: los tipos ya se deducen de los valores y
# repetirlo en cada respuesta hacía que el asistente presentara su análisis como provisional.
TYPE_DISCLAIMER = 'Los tipos estadísticos y semánticos son hipótesis, no decisiones metodológicas. No se han corregido faltantes ni duplicados.'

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
            raise Unreadable('Una celda supera los 2000 caracteres permitidos para la inspección preliminar.')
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




def weighted_summary(pairs, total):
    """numeric_summary() sobre la lista ordenada expandida, sin materializarla.

    pairs: (valor, repeticiones) en orden de primera aparición. Reproduce exactamente
    statistics.quantiles(method='inclusive'), fmean (fsum) y las sumas secuenciales de
    momentos en orden ascendente, que son las operaciones del perfil anterior.
    """
    if total < 2:
        return None
    ordered = sorted(pairs, key=lambda item: item[0])
    bounds, running = [], 0
    for _, count in ordered:
        running += count
        bounds.append(running)

    def at(index):
        return ordered[bisect.bisect_right(bounds, index)][0]

    def expanded(transform):
        return itertools.chain.from_iterable(itertools.repeat(transform(v), c) for v, c in ordered)

    quartiles = []
    for i in range(1, 4):
        j, delta = divmod(i * (total - 1), 4)
        quartiles.append((at(j) * (4 - delta) + at(j + 1) * delta) / 4)
    q1, median, q3 = quartiles
    low, high = q1 - 1.5 * (q3 - q1), q3 + 1.5 * (q3 - q1)
    summary = {'median': significant(median), 'q1': significant(q1), 'q3': significant(q3),
               'outliers_iqr': sum(c for v, c in ordered if v < low or v > high),
               'integers': all(v.is_integer() for v, _ in ordered)}
    mean = math.fsum(expanded(lambda v: v)) / total
    m2 = sum(expanded(lambda v: (v - mean) ** 2)) / total
    if total >= 3 and m2 > 0:
        m3 = sum(expanded(lambda v: (v - mean) ** 3)) / total
        # Coeficiente ajustado de Fisher-Pearson, el mismo criterio que el descriptor de histogramas.
        summary['skewness'] = significant(m3 / m2 ** 1.5 * math.sqrt(total * (total - 1)) / (total - 2))
    return summary


def structure_entry(name, rows, present, distinct):
    repeated = distinct < present
    detail = (f'«{name}» tiene {distinct} identificadores distintos en {present} filas: '
              + ('algunas unidades aparecen varias veces (posible medida repetida o agrupación).' if repeated
                 else 'no se detectan repeticiones de la misma unidad.'))
    return {'identifier': name, 'rows': rows, 'rows_with_identifier': present,
            'distinct_identifiers': distinct, 'repeated': repeated, 'evidence': detail}


def identifier_structure(name, values, rows):
    """Repeticiones de un identificador: evidencia de datos, no confirmación del diseño de muestreo."""
    present = [v for v in values if v is not None and str(v).strip()]
    return structure_entry(name, rows, len(present), len({str(v).strip() for v in present}))


UUID = re.compile(r'[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}', re.I)
ORIGINS = {'d': 'native_temporal', 'b': 'native_boolean', 'i': 'native_numeric', 'f': 'native_numeric', 's': 'native_text'}


class PreviewFailure(Unreadable):
    def __init__(self, step, error_type):
        super().__init__('Statia no pudo interpretar su estructura como tabla.')
        self.diagnostic = {'step': step, 'exception_type': error_type}


def column_entries(con, path, index, typed):
    """Valores limpios distintos con sus repeticiones, en orden de primera aparición."""
    from app.services.columnar import clean_sql

    tag = f't{index}' if typed else "'s'"
    cursor = con.execute(
        f'SELECT tag, v, count(*) FROM (SELECT {tag} AS tag, {clean_sql(index, typed)} AS v, file_row_number AS r '
        f'FROM read_parquet(?, file_row_number=true)) WHERE v IS NOT NULL GROUP BY tag, v ORDER BY min(r)', [str(path)])
    tags, texts, counts = [], [], []
    while batch := cursor.fetchmany(50000):
        for tag_, text, count in batch:
            tags.append(tag_)
            texts.append(text)
            counts.append(count)
    return tags, texts, counts


def batch_entries(con, path, indices, typed):
    """column_entries de varias columnas en una consulta (UNPIVOT): mismas entradas y orden.

    Solo para tablas con pocas filas, donde el coste fijo de cada consulta domina.
    """
    from app.services.columnar import clean_sql

    values = ', '.join(f"{clean_sql(i, typed)} AS v{i}, {f't{i}' if typed else chr(39) + 's' + chr(39)} AS g{i}"
                       for i in indices)
    on = ', '.join(f'(v{i}, g{i}) AS "{i}"' for i in indices)
    cursor = con.execute(
        f'SELECT CAST(i AS INTEGER), tag, v, count(*) FROM (UNPIVOT (SELECT {values}, file_row_number AS r '
        f'FROM read_parquet(?, file_row_number=true)) ON {on} INTO NAME i VALUE v, tag) '
        f'WHERE v IS NOT NULL GROUP BY i, tag, v ORDER BY i, min(r)', [str(path)])
    entries = {i: ([], [], []) for i in indices}
    while batch := cursor.fetchmany(50000):
        for index, tag_, text, count in batch:
            tags, texts, counts = entries[index]
            tags.append(tag_)
            texts.append(text)
            counts.append(count)
    return entries


def python_value(tag, text):
    if tag in ('s', 'd'):
        return text
    if tag == 'i':
        return int(text)
    if tag == 'f':
        return float(text)
    return text == 'True'


def consecutive_rows(con, path, index, typed, inferred):
    """Índice de registros: enteros consecutivos en el orden del archivo (se lee en orden)."""
    from app.services.columnar import clean_sql

    tag = f't{index}' if typed else "'s'"
    cursor = con.execute(f'SELECT {tag}, {clean_sql(index, typed)} FROM read_parquet(?)', [str(path)])
    previous = None
    while batch := cursor.fetchmany(50000):
        for tag_, text in batch:
            if text is None or (tag_ in ('s', 'd') and text in inferred):
                continue
            current = numeric(python_value(tag_, text))
            if previous is not None and current - previous != 1:
                return False
            previous = current
    return True


def column_profile(con, path, index, name, rows, typed, settings, source, entries=None, labels=None):
    """Perfil v2 de una columna (mismo resultado que table_profile) con memoria de una columna.

    `labels`: etiquetas y valores perdidos que declara un archivo de SPSS o Stata.
    """
    labels = labels or {}
    tags, texts, counts = entries or column_entries(con, path, index, typed)
    objects = [python_value(t, x) for t, x in zip(tags, texts)] if typed else texts
    present = sum(counts)
    marker_tokens = {v.strip().casefold() for v in settings.missing_value_markers.split(',') if v.strip()}
    explicit_tokens = {v.casefold() for v in settings.missing_value_overrides.get(name, [])}
    tokens = marker_tokens | explicit_tokens
    # Los perdidos declarados en el archivo no son datos, aunque sean números.
    declared = {i for i, v in enumerate(objects) if is_declared(v, labels['missing'])} if labels.get('missing') else set()
    candidates = Counter()
    for i, (value, count) in enumerate(zip(objects, counts)):
        if i not in declared and isinstance(value, str) and value.casefold() in tokens:
            candidates[value] += count
    numbers_all = [numeric(v) for v in objects]
    # Sin marcadores, range evita listas de índices del tamaño de la columna (mismo recorrido).
    ordinary = [i for i, v in enumerate(objects) if i not in declared and not (isinstance(v, str) and v in candidates)] if candidates or declared else range(len(objects))
    numeric_evidence = sum(counts[i] for i in ordinary) >= 2 and all(numbers_all[i] is not None for i in ordinary)
    # Solo inferir ausencia en columnas por lo demás numéricas. En texto, NA se conserva.
    inferred_tokens = {v for v in candidates if numeric_evidence or v.casefold() in explicit_tokens}
    kept = [i for i, v in enumerate(objects) if i not in declared and v not in inferred_tokens] if inferred_tokens or declared else range(len(objects))
    ambiguous = {v: count for v, count in candidates.items() if v not in inferred_tokens}
    inferred_missing = sum(candidates[v] for v in inferred_tokens)
    if typed:
        # Etiquetas distintas pueden compartir nombre de tipo ('s' y 'd'): se agregan.
        value_counts = Counter()
        for i in kept:
            value_counts[(TYPE_NAMES[tags[i]], texts[i])] += counts[i]
        unique = len(value_counts)
        top = [(value, count) for (_, value), count in value_counts.most_common(5)]
        level_items = lambda: [(value, count) for (_, value), count in value_counts.items()]  # noqa: E731
    else:
        # CSV: cada entrada ya es un texto distinto en orden de primera aparición, así que
        # equivale al Counter sin duplicarlo; nlargest es estable igual que most_common.
        unique = len(kept)
        top = [(texts[i], counts[i]) for i in heapq.nlargest(5, kept, key=counts.__getitem__)]
        level_items = lambda: [(texts[i], counts[i]) for i in kept]  # noqa: E731
    valued = sum(counts[i] for i in kept)
    numbers = [numbers_all[i] for i in kept]
    is_number = bool(kept) and all(v is not None for v in numbers)
    year = bool(kept) and bool(re.search(r'(^|_)(year|año|anio)(_|$)', name, re.I)) and is_number and all(v.is_integer() and 1000 <= v <= 3000 for v in numbers)
    temporal = year or (bool(kept) and all(temporal_value(objects[i]) for i in kept))

    def row_index():
        if declared or not (is_number and rows >= 20 and present == rows and all(v.is_integer() for v in numbers)):
            return False
        if unique != valued or max(numbers) - min(numbers) != valued - 1:
            return False
        return consecutive_rows(con, path, index, typed, inferred_tokens)

    # Con todos sus valores etiquetados es una categoría, aunque tenga muchos códigos o se llame «id_region».
    coded = bool(kept) and all(texts[i] in labels.get('values', ()) for i in kept)
    identifier = bool(kept) and not coded and (bool(IDENTIFIER_NAME.search(name)) or
        all(UUID.fullmatch(str(objects[i])) for i in kept) or row_index())
    physical = 'empty' if not kept else 'boolean' if all(isinstance(objects[i], bool) for i in kept) else 'numeric' if is_number else 'text'
    mixed = bool(kept) and any(v is not None for v in numbers) and not is_number
    measurement = bool(re.search(r'(_mm|_cm|_kg|_g|length|depth|mass|longitud|masa|peso)(_|$)', name, re.I))
    scale = bool(SCALE_NAME.search(name))
    evidence = numeric_evidence_for(numbers, unique, measurement, scale) if is_number and not identifier and not temporal else None
    if evidence and coded:
        evidence = 'categorical_or_ordinal', 'Todos sus valores tienen etiqueta en el archivo: son códigos de categoría o de una escala.'
    statistical = ('identifier' if identifier else 'temporal' if temporal else 'unknown' if not kept else 'mixed' if mixed
                   else evidence[0] if evidence else 'categorical_or_ordinal' if unique <= 12 else 'categorical')
    origins = {ORIGINS[t] for t in tags} if typed else set()
    column = {'name': name, 'physical_type': physical, 'statistical_type': statistical,
              'source_representation': 'csv_text' if source == 'csv' else next(iter(origins)) if len(origins) == 1 else 'native_mixed' if origins else 'empty',
              'inferred_type': 'mixed' if mixed else physical,
              'semantic_hint': 'Identificador probable; confirmar su significado.' if identifier else 'Significado por confirmar con el usuario.',
              'missing': rows - valued, 'unique': unique, 'possible_identifier': identifier,
              'missing_confirmed': rows - present, 'missing_inferred': inferred_missing,
              'ambiguous_missing': ambiguous,
              'missing_markers': {**candidates, **{texts[i]: counts[i] for i in sorted(declared)}},
              'warnings': ([f'{name}: se interpretaron {inferred_missing} marcadores como ausencia para el perfil, sin modificar el original.'] if inferred_missing else [])
                          + ([f'{name}: {sum(ambiguous.values())} cadenas podrían indicar ausencia o categorías legítimas; se conservan hasta confirmar su significado.'] if ambiguous else [])
                          + ([f'{name}: mezcla números y texto no interpretable como número; no se convirtió ni descartó ese texto.'] if mixed else []),
              'possible_temporal': temporal, 'sensitive': bool(SENSITIVE.search(name)),
              'type_evidence': evidence[1] if evidence else None,
              'distribution': [{'value': value[:120], 'count': count} for value, count in top]}
    if labels.get('label'):
        column['label'] = labels['label']
    if labels.get('values'):
        column['value_labels'] = labels['values']
    # También los perdidos declarados con etiqueta que nadie tiene, para no presentarlos como respuestas.
    seen = set(texts) if labels.get('values') else ()
    unused = [code for code in labels.get('values', ()) if code not in seen
              and (is_declared(code, labels.get('missing')) or is_declared(numeric(code), labels.get('missing')))]
    if declared or unused:
        column['declared_missing'] = {**{texts[i]: counts[i] for i in sorted(declared)}, **dict.fromkeys(unused, 0)}
    if unique <= 20 and not column['sensitive'] and not identifier:
        column['levels'] = [{'value': value, 'count': count} for value, count in level_items()]
    if is_number:
        pairs = [(numbers_all[i], counts[i]) for i in kept]
        column.update(min=min(numbers), max=max(numbers),
                      mean=math.fsum(itertools.chain.from_iterable(itertools.repeat(v, c) for v, c in pairs)) / valued)
        if not identifier and not temporal:
            column['numeric_summary'] = weighted_summary(pairs, valued)
    elif temporal:
        column.update(min=min(str(objects[i]) for i in kept), max=max(str(objects[i]) for i in kept))
    unit = None
    if identifier and not temporal and column['missing'] < rows:
        unit = structure_entry(name, rows, present, len(set(texts)) if typed else len(texts))
    return column, unit


def sample_rows(con, path, headers, typed):
    from app.services.columnar import clean_sql, fetch_columns

    width = len(headers)
    select = [clean_sql(i, typed) for i in range(width)] + ([f't{i}' for i in range(width)] if typed else [])
    samples = []
    for row in fetch_columns(con, path, select, ' LIMIT 3'):
        values = [python_value(row[width + i] if typed else 's', row[i]) if row[i] is not None else None
                  for i in range(width)]
        samples.append(dict(zip(headers, values)))
    return samples


def profile_table(con, table, settings, progress=None):
    """Perfil v2 completo de una tabla derivada, una columna cada vez."""
    from app.services.columnar import distinct_rows, row_count

    path, headers, typed, source = table['path'], table['headers'], table['typed'], table['source']
    rows = row_count(con, path)
    columns, units = [], []
    # Tablas anchas con pocas filas: varias columnas por consulta (memoria acotada por filas × lote).
    step = max(1, min(128, 500_000 // max(rows, 1)))
    prefetched = {}
    for index, name in enumerate(headers):
        if step > 1 and index not in prefetched:
            prefetched = batch_entries(con, path, range(index, min(len(headers), index + step)), typed)
        column, unit = column_profile(con, path, index, name, rows, typed, settings, source, prefetched.get(index),
                                      (table.get('labels') or {}).get(name))
        columns.append(column)
        if unit:
            units.append(unit)
        if progress:
            progress((index + 1) / len(headers))
    distinct = distinct_rows(con, path, len(headers), typed)
    return {'profile_version': 2, 'row_count': rows, 'column_count': len(headers), 'columns': columns,
            'missing_count': sum(c['missing'] for c in columns),
            'ambiguous_missing_count': sum(sum(c['ambiguous_missing'].values()) for c in columns),
            'duplicate_rows': rows - distinct,
            'numeric_variables': [c['name'] for c in columns if c['physical_type'] == 'numeric' and not c['possible_identifier'] and not c['possible_temporal']],
            'categorical_variables': [c['name'] for c in columns if c['statistical_type'] in ('categorical', 'categorical_or_ordinal')],
            'possible_identifiers': [c['name'] for c in columns if c['possible_identifier']],
            'possible_temporal_variables': [c['name'] for c in columns if c['possible_temporal']],
            'unit_structure': units,
            'samples': sample_rows(con, path, headers, typed)}


def table_profile(headers, records, settings, source='native'):
    """Compatibilidad: perfila filas en memoria a través del mismo derivado columnar."""
    from app.services.columnar import connect, new_workdir, remove_tree
    from app.services.derivation import Table, profile_headers, write_rows

    workdir = new_workdir()
    try:
        names = profile_headers(headers, settings)
        writer = write_rows(names, records, settings, workdir, 'tabla', source=source, typed=True)
        table = Table('tabla', names, source, writer).finish().describe()
        con = connect(settings, workdir)
        try:
            return profile_table(con, table, settings)
        finally:
            con.close()
    finally:
        remove_tree(workdir)


def instrument_limit(settings):
    # Los instrumentos conservan su flujo y su límite previo de 10 MB.
    return min(settings.max_file_bytes, 10 * 1024 * 1024)


def inspect_file(name: str, data: bytes, role: str, settings: Settings, sheet: str | None = None, header_rows=None):
    """Compatibilidad con bytes en memoria: instrumentos y derivación efímera de datasets.

    Los datasets se inspeccionan en el proceso hijo de ingesta: quien llama no carga DuckDB,
    cuya memoria no se devuelve en Linux y contaría en la barrera conjunta del cálculo.
    """
    if not data:
        invalid('El archivo está vacío.')
    extension = check_format(name, INSTRUMENTS if role == 'instrument' else DATASETS)
    if role == 'instrument':
        if len(data) > instrument_limit(settings):
            raise HTTPException(413, f'El archivo supera el límite de {instrument_limit(settings) // 1048576} MB.')
        return inspect_path(name, None, role, settings, sheet, data=data)[0]
    from app.services.columnar import new_workdir, remove_tree
    from app.services.ingestion_worker import inspect_in_child

    workdir = new_workdir()
    try:
        source = workdir / ('original.' + extension)
        source.write_bytes(data)
        return inspect_in_child(name, source, settings, workdir, sheet, header_rows)
    finally:
        remove_tree(workdir)


def inspect_path(name, path, role, settings, sheet=None, *, workdir=None, progress=None, data=None, header_rows=None):
    """Deriva cada tabla a Parquet en workdir y la perfila; devuelve (metadatos, tablas)."""
    extension = check_format(name, INSTRUMENTS if role == 'instrument' else DATASETS)
    if data is None:
        size = os.path.getsize(path)
        if not size:
            invalid('El archivo está vacío.')
        if size > settings.max_file_bytes:
            from app.services.derivation import size_error

            raise size_error(settings)
    stage = 'derivar_tabla'
    try:
        if role == 'instrument':
            from app.services.instruments import extract_instrument
            return extract_instrument(extension, data, settings), []
        from app.services.columnar import connect
        from app.services.derivation import csv_table, json_table

        def step(start, width):
            return (lambda fraction: progress(start + width * fraction)) if progress else None

        if extension in WORKBOOKS:
            from app.services.workbook import workbook_metadata, workbook_tables

            names, entries = workbook_tables(path, settings, workdir, None if sheet is None else [sheet],
                                             step(0, 0.5), header_rows)
            tables = [entry['table'].describe() for entry in entries if entry['table'] is not None]
            con = connect(settings, workdir)
            try:
                for position, entry in enumerate(entries):
                    table = entry.pop('table')
                    if table is None:
                        continue
                    span = 0.5 / max(1, len(entries))
                    entry['profile'] = profile_table(con, table.describe(), settings, step(0.5 + position * span, span))
                    entry['warnings'] += [warning for c in entry['profile']['columns'] for warning in c['warnings']]
            finally:
                con.close()
            return workbook_metadata(names, entries, sheet, header_rows, extension), tables
        from app.services.sheet_layout import layout_notes

        notes = []
        if extension in ('csv', 'tsv'):
            try:
                derived = csv_table(path, settings, workdir, '\t' if extension == 'tsv' else None,
                                    check_preview_width=True)
            except UnicodeDecodeError:
                raise Unreadable('No se pudo reconocer la codificación del texto.') from None
        elif extension in STATISTICAL:
            from app.services.statfiles import LABELS_SHORTENED, stat_table

            derived = stat_table(path, extension, settings, workdir)
            notes = [LABELS_SHORTENED] if derived.labels_shortened else []
        else:
            derived = json_table(path, settings, workdir)
        table, layout = derived.describe(), derived.layout
        notes = layout_notes(layout) + notes
        if progress:
            progress(0.5)
        stage = 'perfilar_tabla'
        con = connect(settings, workdir)
        try:
            profile = profile_table(con, table, settings, step(0.5, 0.5))
        finally:
            con.close()
        table.pop('labels', None)
        if declared := sum(sum(c.get('declared_missing', {}).values()) for c in profile['columns']):
            notes.append(f'{declared} celdas tienen un código declarado como perdido en el archivo: se cuentan como ausentes y el original no cambia.')
        metadata = {'file_type': extension, 'sheets': ['tabla'], 'selected_sheet': 'tabla',
                    'needs_sheet_selection': False, 'profile': profile,
                    'warnings': [TYPE_DISCLAIMER] + notes + [warning for column in profile['columns'] for warning in column['warnings']]}
        if layout:
            # Lo interpretado al leer queda junto al perfil: Datos, el chat y Corregir usan los mismos nombres.
            metadata['layout'] = layout
        return metadata, [table]
    except HTTPException:
        raise
    except Exception as exc:
        # Un libro o un archivo de SPSS/Stata que no se abre está dañado: el entorno del chat usa las mismas
        # librerías (openpyxl) o no las tiene (xlrd, pyreadstat), así que tampoco podría leer el original.
        if role == 'instrument' or extension not in ('csv', 'tsv', 'json'):
            invalid('No se pudo interpretar el archivo. Comprueba su formato, estructura y límites.')
        # En un texto, un fallo de lectura inesperado no es un riesgo: se guarda y se analiza desde el original.
        raise PreviewFailure(stage, type(exc).__name__) from None
