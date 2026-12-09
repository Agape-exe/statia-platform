export const DATASET_ACCEPT = '.csv,.tsv,.xlsx,.xls,.json,.sav,.dta'

/** Formatos no admitidos que se dejan elegir: el servidor explica a cuál convertirlos. */
export const CONVERTIBLE = '.doc,.ods,.png,.jpg,.jpeg'

export function isWorkbook(file?: { file_type: string }) {
  return file?.file_type === 'xlsx' || file?.file_type === 'xls'
}

/** Un Excel es instrumento solo si se adjunta donde se pide el instrumento. */
export function roleFor(name: string, askingInstrument: boolean) {
  const instrument = askingInstrument
    ? /\.(pdf|docx?|xlsx?|ods|png|jpe?g)$/i
    : /\.(pdf|docx?|png|jpe?g)$/i
  return instrument.test(name) ? 'instrument' : 'dataset'
}
