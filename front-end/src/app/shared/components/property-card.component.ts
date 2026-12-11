import { PhotoComponent } from '@shared/components/photo.component';
import { CurrencyPipe } from '@angular/common';
import { Component, Input } from '@angular/core';
import { RouterLink } from '@angular/router';
import { Property } from '@core/models/api.models';
import { propertyFeatures } from '@core/models/property-options';

@Component({
  selector: 'app-property-card',
  standalone: true,
  imports: [PhotoComponent, RouterLink, CurrencyPipe],
  template: `
    <article class="property-card card">
      <a [routerLink]="['/imoveis', property.slug]" class="media card-media">
        <app-photo [src]="coverImage" [alt]="property.titulo" />
        @if (property.destaque) {
          <span>Destaque</span>
        }
      </a>
      <div class="content">
        <p class="location">{{ property.bairro }} · {{ property.cidade }}</p>
        <h3><a [routerLink]="['/imoveis', property.slug]">{{ property.titulo }}</a></h3>
        @if (property.agrupado) {
          <p class="unit-count">@if (property.unidades_disponiveis != null) { {{property.unidades_disponiveis}} {{property.unidades_disponiveis === 1 ? 'unidade com disponibilidade conferida' : 'unidades com disponibilidade conferida'}} } @else { {{property.quantidade_unidades}} {{property.quantidade_unidades === 1 ? 'unidade no catálogo' : 'unidades no catálogo'}} }</p>
        }
        <strong class="price">@if (numericPrice !== null) { @if (property.agrupado) { <span>A partir de: </span> }{{ numericPrice | currency:'BRL':'symbol':'1.2-2':'pt-BR' }} } @else { Valor sob consulta }</strong>
        @if (property.aviso_comercial) { <p class="unit-count">{{ property.aviso_comercial }}</p> }
        <div class="features">
          @for (feature of features; track $index) { <span>{{ feature }}</span> }
        </div>
        <a class="consult-link" [routerLink]="['/imoveis', property.slug]">{{property.agrupado ? 'Conhecer empreendimento' : 'Ver imóvel'}} <span aria-hidden="true">↗</span></a>
      </div>
    </article>
  `,
  styles: [`
    .unit-count { margin:0; color:#b6bdbb; font-size:.78rem; line-height:1.5; }
    :host {
      display: block;
      min-width: 0;
      height: 100%;
    }

    .property-card {
      display: flex;
      flex-direction: column;
      height: 100%;
      min-width: 0;
      overflow: hidden;
      transition: transform 0.18s ease, border-color 0.18s ease;
    }

    .property-card:hover {
      border-color: rgba(255, 255, 255, 0.48);
      transform: translateY(-3px);
    }

    .media {
      background: #111417;
    }

    app-photo {
      transition: transform 0.45s cubic-bezier(0.22, 1, 0.36, 1), filter 0.2s ease;
    }

    .property-card:hover app-photo {
      transform: scale(1.045);
      filter: saturate(1.08);
    }

    .media span {
      position: absolute;
      left: 12px;
      top: 12px;
      border-radius: 999px;
      background: #ffffff;
      color: #111417;
      padding: 6px 10px;
      font-size: 0.75rem;
      font-weight: 900;
    }

    .content {
      display: flex;
      flex: 1;
      flex-direction: column;
      min-width: 0;
      padding: 16px;
      gap: 8px;
    }

    .location {
      margin: 0;
      color: #ffffff;
      font-size: 0.72rem;
      font-weight: 800;
      text-transform: uppercase;
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }

    h3 {
      margin: 0;
      min-height: 2.7em;
      font-size: 1.05rem;
      line-height: 1.35;
      overflow-wrap: anywhere;
    }

    .price {
      display: block;
      color: #e6e8eb;
      font-size: 1.25rem;
      margin: 0;
      overflow-wrap: anywhere;
    }
    .price > span { display: block; font-size: .78rem; font-weight: 600; color: #b8b8b8; margin-bottom: 2px; }

    .features {
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
      margin-top: 8px;
      padding-top: 12px;
      border-top: 1px solid #30363d;
    }

    .consult-link { margin-top:auto; padding-top:10px; font-size:.85rem; font-weight:700; }
    .features span {
      border: 1px solid #30363d;
      border-radius: 999px;
      color: #b8b8b8;
      padding: 4px 8px;
      font-size: 0.72rem;
    }
    @media (max-width: 600px) { .content { padding:12px; gap:6px; } h3 { min-height:0; font-size: .95rem; } .price { font-size:1.05rem; } .features { gap:4px; padding-top:8px; } .features span { font-size:.68rem; padding:3px 6px; } }
  `],
})
export class PropertyCardComponent {

  @Input({ required: true }) property!: Property;

  get features() { return propertyFeatures(this.property); }

  get coverImage(): string {
    return this.property.imagens?.find((image) => image.imagem_capa)?.imagem
      || this.property.imagens?.[0]?.imagem
      || '';
  }

  get numericPrice(): number | null {
    const value = this.property.valor_exibicao ?? this.property.valor;
    return value == null ? null : Number(value);
  }
}


