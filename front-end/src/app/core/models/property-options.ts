import { Property, PropertyType, TypologySummary } from './api.models';

export const PROPERTY_TYPES: ReadonlyArray<{ value: PropertyType; label: string }> = [
  { value: 'apartamento', label: 'Apartamento' },
  { value: 'terreno', label: 'Área/Terreno' },
  { value: 'lote', label: 'Lote' },
  { value: 'studio', label: 'Studio' },
  { value: 'casa', label: 'Casa' },
  { value: 'condominio', label: 'Condomínio fechado' },
  { value: 'flat', label: 'Flat' },
  { value: 'cobertura', label: 'Cobertura' },
  { value: 'comercial', label: 'Comercial' },
  { value: 'lancamento', label: 'Lançamento' },
  { value: 'em_construcao', label: 'Em construção' },
  { value: 'novo', label: 'Novo' },
  { value: 'pronto', label: 'Pronto' },
];

export const SERVICE_CITIES = ['João Pessoa', 'Cabedelo', 'Bananeiras'] as const;

export function normalizedLocation(value: unknown): string {
  return String(value || '').trim().replace(/\s+/g, ' ').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLocaleLowerCase();
}

export function propertyTypeLabel(type: PropertyType): string {
  return PROPERTY_TYPES.find((option) => option.value === type)?.label ?? type;
}

export function parkingLabel(property: Property): string {
  if (property.agrupado && property.vagas_min != null && property.vagas_max != null) {
    if (property.vagas_min !== property.vagas_max) return `${property.vagas_min} a ${property.vagas_max} vagas`;
    if (property.vagas_max > 0) return `${property.vagas_max} vaga(s)`;
  }
  return property.vagas_rotativas
    ? (property.vagas > 0 ? `${property.vagas} vaga(s) rotativa(s)` : 'Vagas rotativas')
    : `${property.vagas} vagas`;
}

export function propertyArea(property: Property): { value: string | number | null | undefined; label: string } {
  if (!Number(property.area_privativa) && !Number(property.area_total) && Number(property.area_informada) > 0) {
    return { value: property.area_informada, label: 'Área' };
  }
  if (property.tipo === 'terreno' || property.tipo === 'lote' || property.area_privativa == null || property.area_privativa === '') {
    return { value: property.area_total, label: 'Área total' };
  }
  return { value: property.area_privativa, label: 'Área privativa' };
}

export function typologyFeatures(row: TypologySummary): string {
  const parts=[propertyTypeLabel(row.tipo)];
  if(row.quartos) parts.push(`${row.quartos} ${row.quartos===1?'quarto':'quartos'}`);
  const labels={area_privativa:'Área privativa',area_total:'Área total',area_informada:'Área'};
  const format=(value:string)=>Number(value).toLocaleString('pt-BR',{maximumFractionDigits:2});
  for(const key of ['area_privativa','area_total','area_informada'] as const) {
    const range=row.areas_faixas[key];
    if(!range)continue;
    if(key==='area_informada' && (['area_privativa','area_total'] as const).some(k=>Number(row.areas_faixas[k]?.min)===Number(range.min)&&Number(row.areas_faixas[k]?.max)===Number(range.max)))continue;
    parts.push(`${labels[key]}: ${format(range.min)}${Number(range.min)!==Number(range.max)?' a '+format(range.max):''} m²`);
  }
  return parts.join(' · ');
}

export function propertyFeatures(property: Property): string[] {
  const features: string[] = [];
  const types = property.tipologias_disponiveis?.length ? property.tipologias_disponiveis : [property.tipo];
  features.push(types.map(propertyTypeLabel).join(' / '));
  const stage = property.situacao_obra || (['lancamento', 'em_construcao', 'novo', 'pronto'].includes(property.tipo) ? property.tipo : '');
  const stages: Record<string,string> = {em_construcao:'Em construção', entrega_a_confirmar:'Entrega a confirmar', lancamento:'Lançamento', novo:'Novo', pronto:'Pronto'};
  if (stages[stage] && !features.includes(stages[stage])) features.push(stages[stage]);
  if(property.agrupado && property.resumo_tipologias?.length) {
    const summaries=property.resumo_tipologias.map(typologyFeatures);
    if(property.resumo_tipologias.length>1)return [...features.filter(f=>f!==types.map(propertyTypeLabel).join(' / ')), ...summaries];
    return [...features.filter(f=>f!==types.map(propertyTypeLabel).join(' / ')), ...summaries,
      ...((property.vagas_max??property.vagas)>0?[parkingLabel(property)]:[])];
  }
  const rooms = property.quartos_disponiveis || [];
  if (rooms.length) {
    const consecutive = rooms.every((room, i) => i === 0 || room === rooms[i-1] + 1);
    features.push((rooms.length > 1 && consecutive ? rooms[0] + ' a ' + rooms[rooms.length-1] : rooms.join(', ')) + ' quartos');
  } else if (property.quartos > 0) features.push(property.quartos + ' quartos');
  const format = (v: string | number) => Number(v).toLocaleString('pt-BR', {maximumFractionDigits:2});
  const labels = {area_privativa:'Área privativa', area_total:'Área total', area_informada:'Área'};
  const ranges = property.areas_faixas;
  if (ranges && Object.keys(ranges).length) {
    for (const key of ['area_privativa','area_total','area_informada'] as const) {
      const range = ranges[key];
      if (range && !(key === 'area_informada' && (['area_privativa','area_total'] as const).some(k => ranges[k]?.min === range.min && ranges[k]?.max === range.max)))
        features.push(labels[key] + ': ' + format(range.min) + (Number(range.min) !== Number(range.max) ? ' a ' + format(range.max) : '') + ' m²');
    }
  } else {
    const area = propertyArea(property);
    if (area.value != null && Number(area.value) > 0) features.push(area.label + ': ' + format(area.value) + ' m²');
  }
  if (property.vagas > 0 || property.vagas_rotativas || (property.vagas_max ?? 0) > 0) features.push(parkingLabel(property));
  if (!property.agrupado && property.suites > 0) features.push(property.suites + ' suítes');
  if (!property.agrupado && property.banheiros > 0) features.push(property.banheiros + ' banheiros');
  if (property.torre) features.push('Torre ' + property.torre);
  return features;
}
