import fs from 'node:fs/promises';
import { createRequire } from 'node:module';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

const [origen, carpeta, modulos, vista] = process.argv.slice(2);
const resolver = createRequire(path.resolve(modulos, '..', 'resolver.mjs'));
const JSZip = resolver('jszip');
const { SpreadsheetFile, Workbook } = await import(pathToFileURL(resolver.resolve('@oai/artifact-tool')).href);
const { casos, areas, metadatos, totales } = JSON.parse(await fs.readFile(origen, 'utf8'));
const casosPorArea = new Map(areas.map(area => [area, casos.filter(caso => caso.area === area)]));
const libro = Workbook.create();
const matriz = libro.worksheets.add('Matriz de Pruebas');
const fichas = libro.worksheets.add('Casos de Prueba');
const colores = {
  PASE: '#C6EFCE', 'PASE CON OBSERVACIÓN': '#FFF2CC', FALLA: '#FFC7CE', 'NO EJECUTADA': '#E7E6E6',
};
const borde = '#A6A6A6';
const datos = { font: { name: 'Carlito', size: 11, color: '#000000' }, verticalAlignment: 'center', wrapText: true };
const rotulo = { ...datos, fill: '#D9E2F3', font: { ...datos.font, bold: true } };
const cuadricula = { preset: 'all', style: 'thin', color: borde };
const leyenda = `Responsable de las pruebas: ${metadatos.responsable}. `
  + 'Estados de la fuente → Excel: PASE → PASE, OBSERVADO → PASE CON OBSERVACIÓN, '
  + 'NO EJECUTADO → NO EJECUTADA. El mapeo conserva el resultado registrado. '
  + 'Verde: pase. Amarillo: observación. Rojo: falla. Gris: pendiente de ejecución.';

function escribir(hoja, direccion, valores, formato = datos) {
  const rango = hoja.getRange(direccion);
  rango.values = [valores];
  rango.format = formato;
  return rango;
}

function combinar(hoja, direccion, valor, formato = datos) {
  hoja.mergeCells(direccion);
  escribir(hoja, direccion.split(':')[0], [valor], formato);
}

function ancho(hoja, anchos) {
  anchos.forEach((valor, i) => {
    const letra = String.fromCharCode(65 + i);
    hoja.getRange(`${letra}:${letra}`).format.columnWidth = valor;
  });
}

function alto(hoja, fila, puntos) {
  hoja.getRange(`A${fila}`).format.rowHeight = puntos;
}

function lineas(texto, caracteres) {
  return texto.split('\n').reduce((total, linea) => {
    let espacio = 0;
    let n = 1;
    for (const palabra of linea.split(/\s+/)) {
      if (espacio > 0 && espacio + 1 + palabra.length > caracteres) {
        n++;
        espacio = 0;
      }
      espacio += palabra.length + (espacio > 0 ? 1 : 0);
    }
    return total + n;
  }, 0);
}

function anotar(hoja, celda, texto) {
  libro.notes.add({
    id: `${hoja.name}:${celda}`,
    target: { cell: { sheetName: hoja.name, sheetId: hoja.sheetId, address: celda } },
    authorId: '', createdAt: '', body: { plainText: texto },
  });
}

function estado(hoja, celda, caso, detalle = '') {
  const celdaEstado = escribir(hoja, celda, [[caso.estado_excel, detalle].filter(Boolean).join('\n')], {
    ...rotulo, fill: colores[caso.estado_excel], horizontalAlignment: 'center',
  });
  celdaEstado.format.borders = cuadricula;
}

ancho(matriz, [18, 70, 22, 14, 12, 55]);
combinar(matriz, 'B1:F1', 'Plan general de pruebas de Statia Platform', { ...datos, font: rotulo.font });
combinar(matriz, 'B3:F3', `Fecha de creación del plan de pruebas: ${metadatos.fecha}`, { ...datos, font: rotulo.font });
combinar(matriz, 'B4:F4', `Plan de prueba creado por: ${metadatos.responsable}`, { ...datos, font: rotulo.font });
combinar(matriz, 'B5:F5', metadatos.plan);
escribir(matriz, 'A6:F6', ['Caso de Prueba #', 'Casos de Uso', 'Área', 'Estado', 'Severidad', 'Comentarios'], {
  ...rotulo, fill: '#F2F2F2', horizontalAlignment: 'center',
}).format.borders = cuadricula;
alto(matriz, 6, 22.35);

let fila = 7;
for (const [indice, area] of areas.entries()) {
  escribir(matriz, `A${fila}:F${fila}`, [`GRUPO-${indice + 1}.0`, area, area, null, null, 'Grupo de casos'], {
    ...rotulo, fill: '#C6D9F1',
  }).format.borders = cuadricula;
  matriz.getRange(`A${fila}`).format.horizontalAlignment = 'center';
  matriz.getRange(`C${fila}`).format.horizontalAlignment = 'center';
  alto(matriz, fila++, 20.7);
  for (const caso of casosPorArea.get(area)) {
    const comentario = caso.comentario_excel;
    escribir(matriz, `A${fila}:F${fila}`, [caso.cp, caso.titulo, area, null, caso.severidad, comentario])
      .format.borders = cuadricula;
    for (const letra of ['A', 'C', 'E']) {
      matriz.getRange(`${letra}${fila}`).format.horizontalAlignment = 'center';
    }
    matriz.getRange(`F${fila}`).format.font.color = '#595959';
    estado(matriz, `D${fila}`, caso);
    alto(matriz, fila, Math.max(27.15, 14 * lineas(comentario, 53) + 6));
    anotar(matriz, `A${fila}`, `Ficha: ${caso.ruta}/README.md`);
    fila++;
  }
  fila++;
}

const [pases, observados, fallas, pendientes, total] = totales;
combinar(matriz, `B${fila}:F${fila}`, `${total} casos · ${pases} PASE · ${observados} PASE CON OBSERVACIÓN · ${fallas} FALLA · ${pendientes} NO EJECUTADA`, {
  ...datos, font: rotulo.font,
});
fila++;
combinar(matriz, `B${fila}:F${fila}`, leyenda);
anotar(matriz, `B${fila}`, leyenda);
alto(matriz, fila++, 30);
combinar(matriz, `B${fila}:F${fila}`, 'Severidad de Statia: 1 = impacto crítico en flujo o aislamiento, 2 = impacto importante de alcance acotado. Se conserva la numeración de la fuente.');
alto(matriz, fila, 26);

ancho(fichas, [38, 46, 56, 26]);
combinar(fichas, 'A1:D1', 'Casos de Prueba de Statia Platform', { ...rotulo, fill: '#2E74B5', font: { ...rotulo.font, color: '#FFFFFF' } });
alto(fichas, 1, 27.15);
fila = 3;

for (const caso of [...casosPorArea.values()].flat()) {
  const primera = fila;
  const ficha = [
    ['Nro de Caso', caso.cp], ['Área de Prueba', caso.area], ['Tipo de prueba', caso.clase],
    ['Nombre', caso.titulo], ['Rol Usado', caso.rol], ['Asignado a', metadatos.responsable], ['Login del sistema', caso.login],
  ];
  for (const [campo, valor] of ficha) {
    escribir(fichas, `A${fila}`, [campo], rotulo).format.borders = cuadricula;
    combinar(fichas, `B${fila}:D${fila}`, valor);
    fichas.getRange(`B${fila}:D${fila}`).format.borders = { ...cuadricula, preset: 'outside' };
    fila++;
  }
  anotar(fichas, `B${primera}`, `Ficha: ${caso.ruta}/README.md`);
  escribir(fichas, `A${fila}:D${fila}`, ['Pasos del caso de prueba', 'Datos', 'Resultado esperado', 'Resultado de la prueba'], {
    ...rotulo, horizontalAlignment: 'center',
  }).format.borders = cuadricula;
  alto(fichas, fila++, 25.5);

  caso.pasos.forEach((paso, i) => {
    const primero = i === 0;
    const ultimo = i === caso.pasos.length - 1;
    const instruccion = `Paso ${i + 1}: ${paso}`;
    escribir(fichas, `A${fila}:D${fila}`, [instruccion, primero ? caso.datos : null, primero ? caso.esperado : null, null])
      .format.borders = cuadricula;
    if (ultimo) estado(fichas, `D${fila}`, caso, caso.real_excel);
    const altura = Math.max(lineas(instruccion, 35), primero ? lineas(caso.datos, 43) : 0,
      primero ? lineas(caso.esperado, 53) : 0, ultimo ? lineas(`${caso.estado_excel}\n${caso.real_excel}`, 24) : 0);
    alto(fichas, fila++, Math.max(43.2, 14 * altura + 8));
  });

  const comentario = caso.comentario_excel;
  escribir(fichas, `A${fila}`, ['Comentarios / evidencia:'], rotulo).format.borders = cuadricula;
  combinar(fichas, `B${fila}:D${fila}`, comentario, { ...datos, font: { ...datos.font, color: '#595959' } });
  fichas.getRange(`B${fila}:D${fila}`).format.borders = { ...cuadricula, preset: 'outside' };
  alto(fichas, fila, Math.max(30, 14 * lineas(comentario, 115) + 6));
  fila += 2;
}

const xlsx = await SpreadsheetFile.exportXlsx(libro);
const rutaLibro = path.join(carpeta, 'casos de prueba.xlsx');
await xlsx.save(rutaLibro);

// La exportación no incluye las propiedades principales de Office.
const paquete = await JSZip.loadAsync(await fs.readFile(rutaLibro));
const autor = metadatos.responsable.replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;');
paquete.file('docProps/core.xml', '<?xml version="1.0" encoding="UTF-8"?>'
  + '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties"'
  + ' xmlns:dc="http://purl.org/dc/elements/1.1/">'
  + `<dc:creator>${autor}</dc:creator><cp:lastModifiedBy>${autor}</cp:lastModifiedBy></cp:coreProperties>`);
for (const [parte, cierre, entrada] of [
  ['[Content_Types].xml', '</Types>', '<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>'],
  ['_rels/.rels', '</Relationships>', '<Relationship Id="rIdCoreProperties" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/>'],
]) {
  const xml = await paquete.file(parte).async('string');
  paquete.file(parte, xml.replace(cierre, entrada + cierre));
}
await fs.writeFile(rutaLibro, await paquete.generateAsync({ type: 'nodebuffer', compression: 'DEFLATE' }));
if (vista) {
  for (const [sheetName, range, nombre] of [
    [matriz.name, 'A1:F15', 'matriz.png'], [fichas.name, 'A1:D13', 'fichas.png'],
  ]) {
    const png = await libro.render({ sheetName, range, scale: 1, format: 'png' });
    await fs.writeFile(path.join(vista, nombre), new Uint8Array(await png.arrayBuffer()));
  }
}
