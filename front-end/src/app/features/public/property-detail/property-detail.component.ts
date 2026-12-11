import { SiteContentService } from '@core/services/site-content.service';
import { SiteSectionDirective } from '@shared/components/site-section.directive';
import { PhotoComponent } from '@shared/components/photo.component';
import { CurrencyPipe, DatePipe, Location } from '@angular/common';
import { Component, OnInit, inject } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { ActivatedRoute } from '@angular/router';
import { environment } from '@env/environment';
import { Property } from '@core/models/api.models';
import { propertyFeatures } from '@core/models/property-options';
import { LeadService } from '@core/services/lead.service';
import { NotificationService } from '@core/services/notification.service';
import { PropertyService } from '@core/services/property.service';
import { FooterComponent } from '@shared/components/footer.component';
import { HeaderComponent } from '@shared/components/header.component';
import { LoadingComponent } from '@shared/components/loading.component';
import { PropertyCardComponent } from '@shared/components/property-card.component';
import { PropertyMapComponent } from '@shared/components/property-map.component';

@Component({
  selector: 'app-property-detail',
  standalone: true,
  imports: [SiteSectionDirective, PhotoComponent, DatePipe, CurrencyPipe, ReactiveFormsModule, HeaderComponent, FooterComponent, LoadingComponent, PropertyCardComponent, PropertyMapComponent],
  template: `
    <div class="page-shell">
      <app-header />
      @if (loading) {
        <app-loading />
      } @else if (property) {
        <main class="container detail" data-site-page="detail">
          <button class="back-button" type="button" (click)="goBack()">{{site.text('detail','back_label')}}</button>
          <section class="gallery" appSiteSection="detail.gallery">
            <div class="gallery-stage" tabindex="0" role="group" aria-label="Galeria do imóvel. Use as setas ou deslize para navegar."
              (keydown.arrowleft)="movePhoto(-1); $event.preventDefault()" (keydown.arrowright)="movePhoto(1); $event.preventDefault()"
              (pointerdown)="startSwipe($event)" (pointerup)="finishSwipe($event)" (pointercancel)="cancelSwipe()">
              <app-photo class="main-image" [src]="mainImage" [alt]="property.titulo" [eager]="true" [natural]="true" fit="contain" />
              @if (property.imagens.length > 1) {
                <button class="gallery-arrow previous" type="button" aria-label="Foto anterior" (click)="movePhoto(-1)">&lt;</button>
                <button class="gallery-arrow next" type="button" aria-label="Próxima foto" (click)="movePhoto(1)">&gt;</button>
                <span class="gallery-counter" aria-live="polite">{{ activePhotoIndex + 1 }} / {{ property.imagens.length }}</span>
              }
            </div>
            <div class="thumbs">
              @for (image of property.imagens; track image.id) {
                <button type="button" [attr.aria-label]="'Ver foto ' + ($index + 1)" [attr.aria-pressed]="mainImage === image.imagem" [class.active]="mainImage === image.imagem" (click)="mainImage = image.imagem"><app-photo [src]="image.imagem" [alt]="image.legenda || property.titulo" /></button>
              }
            </div>
          </section>

          <section class="content">
            <div appSiteSection="detail.description">
              <span class="eyebrow">{{ property.bairro }} · {{ property.cidade }}</span>
              <h1>{{ property.titulo }}</h1>
              <strong class="price">@if (property.valor_exibicao ?? property.valor; as price) { @if (property.agrupado) { <span>A partir de: </span> }{{ numberValue(price) | currency:'BRL':'symbol':'1.2-2':'pt-BR' }} } @else { Valor sob consulta }</strong>
              @if (property.aviso_comercial) { <p class="stock-note">{{ property.aviso_comercial }}</p> }
              <div class="features">
                @for (feature of features; track $index) { <span>{{ feature }}</span> }
                @if (property.previsao_entrega) { <span>Entrega prevista: {{ property.previsao_entrega.slice(5) }}/{{ property.previsao_entrega.slice(0,4) }}</span> }
              </div>
              @if (property.agrupado) {
                <div class="stock-note">
                  @if (property.unidades_disponiveis != null) {
                    <strong>{{ property.unidades_disponiveis }} {{property.unidades_disponiveis === 1 ? 'unidade disponível' : 'unidades disponíveis'}}</strong>
                    <span>Conferido em {{ property.estoque_conferido_em | date:'dd/MM/yyyy' }} · sujeito a atualização</span>
                  } @else {
                    <strong>{{ property.quantidade_unidades }} {{property.quantidade_unidades === 1 ? 'unidade no catálogo' : 'unidades no catálogo'}}</strong>
                    <span>Consulte a disponibilidade e as condições atuais.</span>
                  }
                </div>
              }
              <h2 class="description-heading">{{ property.agrupado ? 'Sobre o empreendimento' : 'Sobre o imóvel' }}</h2>
              <p class="description">{{ property.descricao_empreendimento || property.descricao }}</p>
              @if (property.latitude != null && property.longitude != null) {
                <h2>Localização {{ property.localizacao_exata ? 'confirmada' : 'aproximada' }}</h2>
                <app-property-map [properties]="[property]" />
              }
            </div>
          </section>

            <aside class="lead-card card" appSiteSection="detail.interest">
              <h2>{{site.text('detail','interest_title')}}</h2>
              <form [formGroup]="leadForm" (ngSubmit)="sendLead()">
                <label>Seu nome<input formControlName="nome" autocomplete="name" placeholder="Como podemos chamar você?"></label>
                <label>Email<input formControlName="email" type="email" autocomplete="email" placeholder="voce@email.com"></label>
                <label>Telefone<input formControlName="telefone" type="tel" autocomplete="tel" placeholder="DDD e número"></label>
                <label>O que você procura?<textarea formControlName="mensagem" placeholder="Conte suas preferências"></textarea></label>
                <button class="btn btn-primary" type="submit" [disabled]="leadForm.invalid">{{site.text('detail','interest_button')}}</button>
              </form>
              <a class="btn btn-secondary whatsapp" [href]="whatsappLink" target="_blank" rel="noopener noreferrer" aria-label="Conversar pelo WhatsApp" title="Conversar pelo WhatsApp"><svg aria-hidden="true" width="24" height="24" viewBox="0 0 32 32" fill="currentColor"><path d="M16 .8A15.1 15.1 0 0 0 3.04 23.7L.9 31l7.5-2A15.2 15.2 0 1 0 16 .8Zm0 27.6a12.4 12.4 0 0 1-6.3-1.7l-.45-.27-4.45 1.17 1.2-4.34-.3-.47a12.45 12.45 0 1 1 10.3 5.61Zm6.82-9.27c-.37-.19-2.21-1.1-2.55-1.22-.34-.12-.59-.19-.83.19-.25.37-.96 1.22-1.18 1.46-.22.25-.43.28-.8.1-.37-.19-1.57-.58-2.99-1.85-1.1-.99-1.85-2.21-2.07-2.58-.22-.37-.02-.57.16-.75.17-.17.37-.43.56-.65.19-.22.25-.37.37-.62.12-.25.06-.46-.03-.65-.09-.19-.83-2.01-1.14-2.76-.3-.72-.6-.62-.83-.63h-.7c-.25 0-.65.09-.99.46-.34.37-1.3 1.27-1.3 3.1s1.33 3.6 1.51 3.84c.19.25 2.6 3.97 6.3 5.57.88.38 1.57.61 2.11.78.89.28 1.7.24 2.34.15.71-.11 2.21-.9 2.52-1.77.31-.87.31-1.61.22-1.77-.09-.15-.34-.25-.71-.43Z"/></svg></a>
            </aside>

          @if (similar.length) {
            <section class="section" appSiteSection="detail.similar">
              <h2>{{site.text('detail','similar_title')}}</h2>
              <div class="similar-grid">
                @for (item of similar; track item.id) {
                  <app-property-card [property]="item" />
                }
              </div>
            </section>
          }
        </main>
      }
      <app-footer />
    </div>
  `,
  styles: [`
    .stock-note { display:grid; gap:6px; padding:18px 0; margin:8px 0 24px; border-block:1px solid #ffffff24; }
    .stock-note strong { font-size:1rem; font-weight:600; }
    .stock-note span { color:#aeb7bc; font-size:.85rem; line-height:1.5; }
    .description-heading { font-size:1.25rem; font-weight:500; }
    .description { white-space:pre-line; max-width:70ch; }
    form label { display:grid; gap:7px; font-size:.82rem; color:#d6d8d6; }
    form input,form textarea { width:100%; min-width:0; }
    .detail[data-site-page] {
      position: relative;
      display: grid;
      grid-template-columns: minmax(0, 1fr) 340px;
      grid-template-areas: 'gallery interest' 'content interest' 'similar similar';
      align-items: start;
      gap: 28px 32px;
      padding: 28px 0 0;
    }

    .back-button {
      position: absolute;
      top: 8px;
      left: -32px;
      z-index: 5;
      display: inline-flex;
      align-items: center;
      gap: 8px;
      min-height: 42px;
      border: 1px solid rgba(255, 255, 255, 0.38);
      border-radius: 999px;
      background: rgba(17, 20, 23, 0.88);
      backdrop-filter: blur(10px);
      color: #e6e8eb;
      font-weight: 900;
      padding: 0 16px;
      margin: 0;
      transition: background 0.18s ease, transform 0.18s ease;
    }

    .back-button:hover {
      background: rgba(255, 255, 255, 0.12);
      transform: translateX(-2px);
    }

    .gallery {
      grid-area: gallery;
      min-width: 0;
      display: grid;
      gap: 12px;
      animation: fadeUp 0.45s ease both;
    }

    .gallery-stage { position: relative; display: grid; width: fit-content; max-width: 100%; justify-self: center; border-radius: 8px; overflow: hidden; touch-action: pan-y pinch-zoom; user-select: none; }
    .gallery-arrow { position: absolute; top: 0; bottom: 0; width: 64px; max-width: 18%; min-width: 44px; border: 0; border-radius: 0; color: #fff; display: grid; place-items: center; font: 400 34px/1 Arial, sans-serif; text-shadow: 0 1px 5px #000b; z-index: 2; transition: background .2s; }
    .gallery-arrow.previous { left: 0; background: linear-gradient(90deg,#0004,transparent); }
    .gallery-arrow.next { right: 0; background: linear-gradient(270deg,#0004,transparent); }
    .gallery-arrow:hover { background: #0003; }
    .gallery-arrow:focus-visible { outline: 2px solid #fff; outline-offset: -5px; }
    .gallery-counter { position: absolute; bottom: 12px; left: 50%; transform: translateX(-50%); background: #0007; border-radius: 16px; color: #fff; padding: 5px 12px; font-size: 12px; pointer-events: none; }
    .main-image {
      width: fit-content;
      max-width: 100%;
      height: auto;
      justify-self: center;
      border-radius: 8px;
      transition: opacity 0.2s ease;
    }

    .thumbs {
      display: flex;
      gap: 10px;
      overflow-x: auto;
    }

    .thumbs button {
      border: 1px solid #30363d;
      border-radius: 8px;
      background: transparent;
      padding: 0;
      overflow: hidden;
      min-width: 120px;
      opacity: 0.72;
      transition: border-color 0.18s ease, opacity 0.18s ease, transform 0.18s ease;
    }

    .thumbs button:hover,
    .thumbs button.active {
      border-color: #ffffff;
      opacity: 1;
      transform: translateY(-1px);
    }

    .thumbs app-photo {
      width: 120px;
      height: 82px;
      object-fit: cover;
    }

    .content {
      grid-area: content;
      min-width: 0;
      animation: fadeUp 0.5s ease both;
      animation-delay: 0.08s;
    }

    h1 {
      margin: 10px 0 14px;
      font-size: clamp(1.8rem, 3.5vw, 3rem);
      line-height: 1.04;
    }

    .price {
      color: #e6e8eb;
      font-size: 2rem;
    }

    .features {
      display: flex;
      flex-wrap: wrap;
      gap: 10px;
      margin: 22px 0;
    }

    .price span { font-size: .7em; }

    .features span {
      border: 1px solid #30363d;
      border-radius: 3px;
      color: #b8b8b8;
      padding: 8px 12px;
    }

    .description {
      color: #d8d8d8;
      line-height: 1.8;
    }

    .map,
    .lead-card {
      grid-area: interest;
      min-width: 0;
      align-self: start;
      padding: 20px;
    }

    .lead-card {
      position: sticky;
      top: 98px;
      box-shadow: 0 20px 60px rgba(0, 0, 0, 0.18);
    }

    form {
      display: grid;
      gap: 10px;
    }

    input,
    textarea {
      border: 1px solid #30363d;
      border-radius: 8px;
      background: #12161a;
      color: #f5f5f5;
      padding: 12px;
    }

    textarea {
      min-height: 110px;
    }

    .whatsapp {
      width: 100%;
      margin-top: 10px;
    }

    .similar-grid {
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 18px;
    }

    .detail > .section { grid-area: similar; min-width: 0; }

    @media (max-width: 1280px) {
      .back-button { left: 8px; }
    }

    @media (max-width: 900px) {
      .similar-grid {
        grid-template-columns: 1fr;
      }

      .lead-card {
        position: static;
      }

      .detail[data-site-page] {
        grid-template-columns: minmax(0, 1fr);
        grid-template-areas: 'gallery' 'content' 'interest' 'similar';
        padding-top: 22px;
      }

      .thumbs {
        padding-bottom: 4px;
        scroll-snap-type: x proximity;
      }

      .thumbs button {
        scroll-snap-align: start;
      }
    }



    @keyframes fadeUp {
      from {
        opacity: 0;
        transform: translateY(14px);
      }

      to {
        opacity: 1;
        transform: translateY(0);
      }
    }
  `],
})
export class PropertyDetailComponent implements OnInit {
 readonly site=inject(SiteContentService);
  get features() { return this.property ? propertyFeatures(this.property) : []; }
  private readonly route = inject(ActivatedRoute);
  private readonly fb = inject(FormBuilder);
  private readonly propertyService = inject(PropertyService);
  private readonly leadService = inject(LeadService);
  private readonly notification = inject(NotificationService);
  private readonly location = inject(Location);

  property: Property | null = null;
  similar: Property[] = [];
  mainImage = '';
  private swipeStart: { x: number; y: number; pointerId: number } | null = null;
  get activePhotoIndex(): number { return Math.max(0, this.property?.imagens.findIndex(image => image.imagem === this.mainImage) ?? 0); }
  movePhoto(direction: number): void {
    const images = this.property?.imagens;
    if (!images || images.length < 2) return;
    this.mainImage = images[(this.activePhotoIndex + direction + images.length) % images.length].imagem;
  }
  startSwipe(event: PointerEvent): void {
    if (!event.isPrimary || event.button !== 0 || (event.target as Element).closest('button')) return;
    this.swipeStart = { x: event.clientX, y: event.clientY, pointerId: event.pointerId };
    (event.currentTarget as HTMLElement).setPointerCapture(event.pointerId);
  }
  finishSwipe(event: PointerEvent): void {
    const start = this.swipeStart;
    this.swipeStart = null;
    if (!start || start.pointerId !== event.pointerId) return;
    const element = event.currentTarget as HTMLElement;
    if (element.hasPointerCapture(event.pointerId)) element.releasePointerCapture(event.pointerId);
    const dx = event.clientX - start.x, dy = event.clientY - start.y;
    if (Math.abs(dx) >= 40 && Math.abs(dx) > Math.abs(dy) * 1.25) this.movePhoto(dx < 0 ? 1 : -1);
  }
  cancelSwipe(): void { this.swipeStart = null; }
  loading = true;

  readonly leadForm = this.fb.nonNullable.group({
    nome: ['', Validators.required],
    email: ['', [Validators.required, Validators.email]],
    telefone: ['', Validators.required],
    mensagem: ['Tenho interesse neste imóvel.'],
  });

  ngOnInit(): void {
    const slug = this.route.snapshot.paramMap.get('slug') || '';
    this.propertyService.getPropertyBySlug(slug).subscribe({
      next: (property) => {
        this.property = property;
        this.mainImage = property.imagens?.find(image=>image.imagem_capa)?.imagem || property.imagens?.[0]?.imagem || '';
        this.loading = false;
        this.loadSimilar(property);
      },
      error: () => {
        this.loading = false;
      },
    });
  }

  get whatsappLink(): string {
    const text = encodeURIComponent(`Olá, gostaria de consultar a disponibilidade e condições de ${this.property?.titulo} (${this.property?.finalidade || ""}).`);
    return `${this.site.whatsapp()}?text=${text}`;
  }

  numberValue(value: string | number): number {
    return Number(value || 0);
  }

  goBack(): void {
    if (window.history.length > 1) {
      this.location.back();
      return;
    }
    window.location.href = '/imoveis';
  }

  sendLead(): void {
    if (!this.property || this.leadForm.invalid) {
      return;
    }

    this.leadService.createLead({
      ...this.leadForm.getRawValue(),
      imovel: this.property.id,
      origem: 'formulario',
    }).subscribe({
      next: () => {
        this.notification.show({ type: 'success', text: 'Interesse enviado. A SERVE entrará em contato.' });
        this.leadForm.reset({ mensagem: 'Tenho interesse neste imóvel.' });
      },
      error: () => this.notification.show({ type: 'error', text: 'Não foi possível enviar o interesse agora.' }),
    });
  }

  private loadSimilar(property: Property): void {
    this.propertyService.listPublicProperties({ bairro: property.bairro }).subscribe((response) => {
      this.similar = response.results.filter((item) => item.id !== property.id).slice(0, 3);
    });
  }
}


