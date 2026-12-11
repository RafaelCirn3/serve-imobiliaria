export interface PaginatedResponse<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

export type PropertyStatus = 'rascunho' | 'publicado' | 'vendido' | 'alugado' | 'inativo';
export type PropertyType = 'apartamento' | 'casa' | 'cobertura' | 'terreno' | 'lote' | 'studio' | 'comercial' | 'condominio' | 'flat' | 'lancamento' | 'em_construcao' | 'novo' | 'pronto';
export type PropertyPurpose = 'venda' | 'aluguel';
export type LeadStatus = 'novo' | 'em_atendimento' | 'finalizado' | 'descartado';

export interface PropertyImage {
  id: number;
  imagem: string;
  legenda: string;
  ordem: number;
  imagem_capa: boolean;
  criado_em?: string;
}

export interface Property {
  disponibilidade?: 'confirmada' | 'sujeita_confirmacao';
  aviso_comercial?: string;
  data_referencia_comercial?: string;
  resumo_tipologias?: TypologySummary[];
  preco_base?: 'catalogo';
  descricao_empreendimento?: string;
  unidades_disponiveis?: number | null;
  estoque_conferido_em?: string | null;
  empreendimento?: string; construtora?: string; unidade?: string; andar?: string; torre?: string;
  tipologia?: string; area_informada?: string | number | null; agrupar_publicacao?: boolean;
  previsao_entrega?: string; situacao_obra?: string; registro_incorporacao?: string;
  vagas_min?: number; vagas_max?: number;
  origem_comercial?: string;
  quartos_min?: number | null; quartos_max?: number | null;
  quartos_disponiveis?: number[];
  tipologias_disponiveis?: PropertyType[];
  torres_disponiveis?: string[];
  areas_faixas?: Partial<Record<'area_privativa' | 'area_total' | 'area_informada', {min: string; max: string}>>;
  id: number;
  titulo: string;
  slug: string;
  descricao: string;
  tipo: PropertyType;
  finalidade: PropertyPurpose;
  status?: PropertyStatus;
  destaque: boolean;
  valor: string | number | null;
  agrupado?: boolean;
  quantidade_unidades?: number;
  valor_exibicao?: string | number | null;
  valor_condominio?: string | number | null;
  valor_iptu?: string | number | null;
  regiao?: number | null;
  cidade: string;
  bairro: string;
  endereco?: string;
  cep?: string;
  uf?: string;
  logradouro?: string;
  numero?: string;
  complemento?: string;
  latitude?: string | number | null;
  longitude?: string | number | null;
  localizacao_exata?: boolean;
  area_total?: string | number | null;
  area_privativa?: string | number | null;
  quartos: number;
  suites: number;
  banheiros: number;
  vagas: number;
  vagas_rotativas: boolean;
  aceita_financiamento: boolean;
  mobiliado: boolean;
  possui_piscina: boolean;
  possui_academia: boolean;
  possui_elevador: boolean;
  possui_area_gourmet: boolean;
  descricao_seo?: string;
  titulo_seo?: string;
  criado_em?: string;
  atualizado_em?: string;
  publicado_em?: string | null;
  imagens: PropertyImage[];
}

export interface TypologySummary {
  tipo: PropertyType;
  quartos: number | null;
  areas_faixas: Partial<Record<'area_privativa' | 'area_total' | 'area_informada', {min: string; max: string}>>;
  valor_inicial: string | null;
}

export interface ProjectReview {
  grupo:string; property_id:number; empreendimento:string; cidade:string; bairro:string;
  finalidade:string; origem:string; unidades_cadastradas:number;
  valor_inicial:string|null; unidade_preco_referencia_id:number|null;
  status_unidades:Record<string,number>; grupos_relacionados:string[];
  pendencias:Record<string,number>; estado:string; publicacao_aprovada:false;
  unidades:Array<{id:number;unidade:string;torre:string;status:string;valor:string|null}>;
}

export type PropertyPayload = Omit<
  Property,
  'id' | 'slug' | 'criado_em' | 'atualizado_em' | 'publicado_em' | 'imagens'
>;

export interface PropertyFilters {
  visualizacao?: 'lista' | 'mapa';
  cidade?: string;
  bairro?: string;
  logradouro?: string;
  cep?: string;
  tipo?: string;
  finalidade?: string;
  valor_min?: string | number;
  valor_max?: string | number;
  quartos?: string | number;
  suites?: string | number;
  vagas?: string | number;
  vagas_rotativas?: string;
  area_min?: string | number;
  area_max?: string | number;
  area_total_min?: string | number;
  area_total_max?: string | number;
  destaque?: boolean | string;
  status?: string;
  ordering?: string;
  search?: string;
  page?: number;
}

export interface MapProperty {
  agrupado?: boolean; valor_exibicao?: string | number | null; quantidade_unidades?: number;
  id: number; titulo: string; slug: string; valor: string | number | null; cidade: string; bairro: string;
  latitude?: string | number | null; longitude?: string | number | null; localizacao_exata?: boolean;
  foto?: string | null; imagens?: PropertyImage[];
}

export interface MapResponse {
  count: number; geolocalizados: number; sem_coordenadas: number; limite: number; truncado: boolean; results: MapProperty[];
}

export interface PropertyUnit {
  torre: string; tipo: PropertyType; finalidade: PropertyPurpose;
  valor: string | number | null; area_informada: string | number | null;
  area_total: string | number | null; area_privativa: string | number | null;
  quartos: number; suites: number; banheiros: number; vagas: number;
}

export interface Lead {
  id: number;
  imovel?: number | null;
  imovel_titulo?: string;
  nome: string;
  email: string;
  telefone: string;
  mensagem: string;
  origem: 'formulario' | 'whatsapp' | 'botao_contato' | 'venda_imovel';
  fotos?: { id: number; imagem: string }[];
  dados_imovel?: Record<string, string | number | null>;
  notificacao_status?: 'nao_aplicavel' | 'pendente' | 'enviado' | 'falhou';
  notificacao_tentativas?: number;
  status?: LeadStatus;
  criado_em?: string;
}

export interface Region {
  id: number;
  nome: string;
  cidade: string;
  descricao: string;
  imagem?: string | null;
  ativo: boolean;
}

export interface RegionPayload {
  nome?: string;
  cidade?: string;
  descricao?: string;
  imagem?: File | null;
  ativo?: boolean;
}

export interface Banner {
  id: number;
  titulo: string;
  subtitulo: string;
  imagem: string;
  botao_texto: string;
  botao_link: string;
  ativo: boolean;
  ordem: number;
}

export interface BannerPayload {
  titulo?: string;
  subtitulo?: string;
  imagem?: File | null;
  botao_texto?: string;
  botao_link?: string;
  ativo?: boolean;
  ordem?: number;
}

export interface LoginResponse {
  access: string;
  refresh: string;
  user: {
    id: number;
    nome: string;
    email: string;
    is_staff: boolean;
    is_superuser: boolean;
  };
}



export interface HomeContent {
  hero_title: string; hero_subtitle: string;
  featured_label: string; featured_title: string;
  regions_label: string; regions_title: string;
  investment_label: string; investment_title: string;
  investment_body: string; investment_extra: string;
  owner_label: string; owner_title: string; owner_body: string; owner_button: string;
}

export interface PropertyCarousel {
  id: number;
  titulo: string;
  subtitulo: string;
  ordem: number;
  ativo: boolean;
  imoveis: number[];
  properties?: Property[];
}

export type SectionImageSection = 'tourism' | 'investment';
export interface SectionImage { id: number; section: SectionImageSection; image: string; caption: string; active: boolean; position: number; }
