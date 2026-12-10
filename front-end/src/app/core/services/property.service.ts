import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';
import { environment } from '@env/environment';
import { PaginatedResponse, Property, PropertyFilters, PropertyImage, PropertyPayload, ProjectReview } from '../models/api.models';
import { toHttpParams } from './api-utils';
import { MapResponse } from '../models/api.models';

@Injectable({ providedIn: 'root' })
export class PropertyService {
  listAdminProjects(filters: PropertyFilters = {}): Observable<PaginatedResponse<ProjectReview>> {
    return this.http.get<PaginatedResponse<ProjectReview>>(`${this.adminUrl}/empreendimentos/`,{params:toHttpParams(filters)});
  }
  projectPreview(id:number|string): Observable<{publicacao:Property;gestao:{unidades_cadastradas:number;unidade_preco_referencia_id:number|null;unidade_preco_referencia:string|null}}> {
    return this.http.get<{publicacao:Property;gestao:{unidades_cadastradas:number;unidade_preco_referencia_id:number|null;unidade_preco_referencia:string|null}}>(`${this.adminUrl}/${id}/previa-empreendimento/`);
  }
  getProjectContent(id: string): Observable<any> { return this.http.get(`${this.adminUrl}/${id}/conteudo-empreendimento/`); }
  saveProjectContent(id: string, data: unknown): Observable<any> { return this.http.patch(`${this.adminUrl}/${id}/conteudo-empreendimento/`, data); }
  extractBook(id: string, book: File, pages: string): Observable<any> {
    const data = new FormData(); data.append('book', book); data.append('paginas', pages);
    return this.http.post(`${this.adminUrl}/${id}/extrair-book/`, data);
  }
  publicSummary(): Observable<{anuncios:number;empreendimentos:number;unidades_catalogadas:number;unidades_disponiveis_confirmadas:number|null;empreendimentos_com_estoque_conferido:number}> {
    return this.http.get<{anuncios:number;empreendimentos:number;unidades_catalogadas:number;unidades_disponiveis_confirmadas:number|null;empreendimentos_com_estoque_conferido:number}>(`${this.baseUrl}/resumo-publico/`);
  }
  private readonly http = inject(HttpClient);
  private readonly baseUrl = `${environment.apiUrl}/imoveis`;
  private readonly adminUrl = `${environment.apiUrl}/admin/imoveis`;

  adminSummary(): Observable<{total:number;publicados:number;rascunhos:number;sem_fotos:number;leads:number}> {
    return this.http.get<{total:number;publicados:number;rascunhos:number;sem_fotos:number;leads:number}>(`${this.adminUrl}/resumo/`);
  }

  listPublicProperties(filters: PropertyFilters = {}): Observable<PaginatedResponse<Property>> {
    return this.http.get<PaginatedResponse<Property>>(`${this.baseUrl}/`, { params: toHttpParams(filters) });
  }

  getPropertyBySlug(slug: string): Observable<Property> {
    return this.http.get<Property>(`${this.baseUrl}/${slug}/`);
  }

  getFeaturedProperties(): Observable<PaginatedResponse<Property>> {
    return this.http.get<PaginatedResponse<Property>>(`${this.baseUrl}/destaques/`);
  }

  mapProperties(filters: PropertyFilters): Observable<MapResponse> {
    const { page, visualizacao, ...query } = filters;
    return this.http.get<MapResponse>(`${this.baseUrl}/mapa/`, { params: toHttpParams(query) });
  }

  searchProperties(query: string, filters: PropertyFilters = {}): Observable<PaginatedResponse<Property>> {
    return this.listPublicProperties({ ...filters, search: query });
  }

  listAdminProperties(filters: PropertyFilters = {}): Observable<PaginatedResponse<Property>> {
    return this.http.get<PaginatedResponse<Property>>(`${this.adminUrl}/`, { params: toHttpParams(filters) });
  }

  getAdminProperty(id: number | string): Observable<Property> {
    return this.http.get<Property>(`${this.adminUrl}/${id}/`);
  }

  createProperty(payload: PropertyPayload): Observable<Property> {
    return this.http.post<Property>(`${this.adminUrl}/`, payload);
  }

  updateProperty(id: number | string, payload: Partial<PropertyPayload>): Observable<Property> {
    return this.http.patch<Property>(`${this.adminUrl}/${id}/`, payload);
  }

  deleteProperty(id: number): Observable<void> {
    return this.http.delete<void>(`${this.adminUrl}/${id}/`);
  }

  uploadPropertyImages(propertyId: number | string, files: File[], data: Record<string, string | number | boolean> = {}): Observable<PropertyImage[]> {
    const formData = new FormData();
    files.forEach((file) => formData.append('imagens', file));
    Object.entries(data).forEach(([key, value]) => formData.append(key, String(value)));
    return this.http.post<PropertyImage[]>(`${this.adminUrl}/${propertyId}/imagens/`, formData);
  }

  updatePropertyImage(propertyId: number | string, imageId: number, payload: Partial<PropertyImage>): Observable<PropertyImage> {
    return this.http.patch<PropertyImage>(`${this.adminUrl}/${propertyId}/imagens/${imageId}/`, payload);
  }

  deletePropertyImage(propertyId: number | string, imageId: number): Observable<void> {
    return this.http.delete<void>(`${this.adminUrl}/${propertyId}/imagens/${imageId}/`);
  }
}


