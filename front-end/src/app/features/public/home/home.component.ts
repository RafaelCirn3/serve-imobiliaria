import { SiteContentService } from '@core/services/site-content.service';
import { SiteSectionDirective } from '@shared/components/site-section.directive';
import { mediaUrl } from '@core/services/media-url';
import { Component, OnInit, HostListener, effect, inject } from '@angular/core';
import { Banner, Property, Region, HomeContent, PropertyCarousel, SectionImage } from '@core/models/api.models';
import { PropertyService } from '@core/services/property.service';
import { EmptyStateComponent } from '@shared/components/empty-state.component';
import { FooterComponent } from '@shared/components/footer.component';
import { HeaderComponent } from '@shared/components/header.component';
import { LoadingComponent } from '@shared/components/loading.component';
import { PropertyCardComponent } from '@shared/components/property-card.component';
import { SearchBarComponent } from '@shared/components/search-bar.component';
import { SaleDialogService } from '@core/services/sale-dialog.service';
import { RouterLink } from '@angular/router';

@Component({
  selector: 'app-home',
  standalone: true,
  imports: [RouterLink, SiteSectionDirective, HeaderComponent, FooterComponent, SearchBarComponent, PropertyCardComponent, LoadingComponent, EmptyStateComponent],
  template: `
    <div class="page-shell" data-site-page="home">
      <app-header />
      <section appSiteSection="home.hero" class="hero">
        @for (banner of banners; track banner.id; let i = $index) {
          <div class="hero-slide" [class.visible]="i === heroIndex" [style.background-image]="'url(' + mediaUrl(banner.imagem) + ')'"></div>
        }
        <div class="container hero-content">
          @if (banners.length && banners[heroIndex]; as activeBanner) {
            <h1>{{ activeBanner.titulo || content.hero_title }}</h1>
            <p>{{ activeBanner.subtitulo || content.hero_subtitle }}</p>
          } @else {
            <h1>{{ content.hero_title }}</h1>
            <p>{{ content.hero_subtitle }}</p>
          }
          @if (totalPublicProperties !== null) {
            <p class="catalog-summary" aria-live="polite">{{ totalPublicProperties }} anúncios · {{ totalCatalogUnits }} unidades no catálogo</p>
            @if (confirmedUnits !== null) { <p class="stock-summary">{{ confirmedUnits }} unidades com disponibilidade conferida em {{ checkedProjects }} empreendimentos</p> }
          }
          <button appSiteSection="general.floating" class="owner-hero-cta" type="button" (click)="saleDialog.open()" aria-haspopup="dialog">{{site.text('general','floating_label')}}</button>
        </div>
        @if (banners.length > 1) {
          <div class="hero-controls">
            <button type="button" aria-label="Slide anterior" (click)="moveHero(-1)">‹</button>
            <span aria-live="polite">{{ heroIndex + 1 }} / {{ banners.length }}</span>
            <button type="button" aria-label="Próximo slide" (click)="moveHero(1)">›</button>
          </div>
        }
      </section>

      <section appSiteSection="home.search" class="search-section" aria-labelledby="search-section-title">
        <div class="container">
          <h2 id="search-section-title">{{site.text('home','search_title')}}</h2>
          <p>{{site.text('home','search_body')}}</p>
          <app-search-bar variant="hero" />
          <nav class="category-shortcuts" aria-label="Buscar por tipo de imóvel">
            @for (category of categories; track category.value) {
              <a [routerLink]="['/imoveis']" [queryParams]="{tipo: category.value}">
                <svg viewBox="0 0 32 32" fill="none" stroke="currentColor" stroke-width="1.4" aria-hidden="true"><path [attr.d]="category.icon" /></svg>
                <span>{{ category.label }}</span><span class="shortcut-arrow" aria-hidden="true">↗</span>
              </a>
            }
          </nav>
        </div>
      </section>

      <section appSiteSection="home.featured" class="section featured-section">
        <div class="container">
          <span class="eyebrow">{{ content.featured_label }}</span>
          <div class="featured-heading"><h2 class="section-title">{{ content.featured_title }}</h2><a class="all-properties" href="/imoveis">{{site.text('home','all_properties')}}</a></div>
          @if (loadingFeatured) {
            <app-loading />
          } @else if (featured.length) {
            <div class="carousel-shell" (touchstart)="touchStart($event)" (touchend)="touchEnd($event)">
              <div class="carousel-head">
                <p class="muted">{{site.text('home','carousel_hint')}}</p>
                <div class="carousel-actions">
                  <button class="carousel-btn" type="button" aria-label="Imóveis anteriores" (click)="previousFeatured()">&lsaquo;</button>
                  <button class="carousel-btn" type="button" aria-label="Próximos imóveis" (click)="nextFeatured()">&rsaquo;</button>
                </div>
              </div>
              <div class="carousel-viewport">
                <div class="carousel-track" [style.transform]="carouselTransform">
                  @for (property of featured; track property.id) {
                    <div class="carousel-slide">
                      <app-property-card [property]="property" />
                    </div>
                  }
                </div>
              </div>
              <div class="carousel-dots" aria-label="Navegação dos imóveis em destaque">
                @for (index of carouselDots; track index) {
                  <button type="button" [class.active]="index === featuredIndex" (click)="goToFeatured(index)" [attr.aria-label]="'Ir para grupo ' + (index + 1)"></button>
                }
              </div>
            </div>
          } @else {
            <app-empty-state title="Nenhum destaque publicado" message="Assim que houver imóveis em destaque, eles aparecerão aqui." />
          }
        </div>
      </section>

      <div appSiteSection="home.carousels">
      @for (carousel of extraCarousels; track carousel.id) {
        @if (carousel.properties?.length) {
          <section class="section">
            <div class="container">
              <h2 class="section-title">{{ carousel.titulo }}</h2>
              @if (carousel.subtitulo) { <p class="muted">{{ carousel.subtitulo }}</p> }
              <div class="carousel-shell" (touchstart)="touchStart($event)" (touchend)="touchExtra($event,carousel)">
                <div class="carousel-head">
                  <span class="muted">{{ carousel.properties?.length }} imóveis</span>
                  <div class="carousel-actions">
                    <button class="carousel-btn" type="button" [attr.aria-label]="'Voltar imóveis de ' + carousel.titulo" (click)="moveExtra(carousel,-1)">‹</button>
                    <button class="carousel-btn" type="button" [attr.aria-label]="'Avançar imóveis de ' + carousel.titulo" (click)="moveExtra(carousel,1)">›</button>
                  </div>
                </div>
                <div class="carousel-viewport">
                  <div class="carousel-track" [style.transform]="extraTransform(carousel)">
                    @for (property of carousel.properties ?? []; track property.id) {
                      <div class="carousel-slide"><app-property-card [property]="property" /></div>
                    }
                  </div>
                </div>
              </div>
            </div>
          </section>
        }
      }
      </div>
      <section appSiteSection="home.regions" class="section regions">
        <div class="container">
          <span class="eyebrow">{{ content.regions_label }}</span>
          <h2 class="section-title">{{ content.regions_title }}</h2>
          @if (tourismImages.length) {
            <div class="carousel-head">
              <span class="muted">Deslize para explorar</span>
              <div class="carousel-actions">
                <button class="carousel-btn" type="button" aria-label="Imagem turística anterior" (click)="scrollRegions(tourismTrack,-1)">‹</button>
                <button class="carousel-btn" type="button" aria-label="Próxima imagem turística" (click)="scrollRegions(tourismTrack,1)">›</button>
              </div>
            </div>
            <div #tourismTrack class="tourism-track" tabindex="0" aria-label="Carrossel de pontos turísticos">
              @for (image of tourismImages; track image.id) {
                <figure class="tourism-slide"><img [src]="mediaUrl(image.image)" [alt]="image.caption || 'Ponto turístico'" loading="lazy">
                  @if (image.caption) {<figcaption>{{ image.caption }}</figcaption>}
                </figure>
              }
            </div>
          } @else {
            <div class="region-actions carousel-actions">
              <button class="carousel-btn" type="button" aria-label="Regiões anteriores" (click)="scrollRegions(regionTrack,-1)">‹</button>
              <button class="carousel-btn" type="button" aria-label="Próximas regiões" (click)="scrollRegions(regionTrack,1)">›</button>
            </div>
            <div #regionTrack class="region-grid" tabindex="0" aria-label="Regiões mais procuradas">
              @for (region of regions; track region.id) {
                <article class="region-card card">
                  <figure class="card-media"><img [src]="regionImage(region)" [alt]="region.nome"></figure>
                  <div><h3>{{ region.nome }}</h3><p>{{ region.descricao || 'Ver imóveis neste bairro' }}</p></div>
                </article>
              }
            </div>
          }
        </div>
      </section>

      <section appSiteSection="home.investment" class="section invest">
        <div class="container split">
          <div>
            <span class="eyebrow">{{ content.investment_label }}</span>
            <h2 class="section-title">{{ content.investment_title }}</h2>
          </div>
          <div>
            @if (investmentImages.length) {
              <div class="editorial-gallery">
                <button type="button" aria-label="Imagem anterior da orla" (click)="moveGallery('investment',-1)">‹</button>
                <figure><img [src]="mediaUrl(investmentImages[investmentIndex].image)" [alt]="investmentImages[investmentIndex].caption || 'Orla de João Pessoa'">
                  @if (investmentImages[investmentIndex].caption) {<figcaption>{{ investmentImages[investmentIndex].caption }}</figcaption>}
                </figure>
                <button type="button" aria-label="Próxima imagem da orla" (click)="moveGallery('investment',1)">›</button>
              </div>
            }
            <div class="card text-card">
              <p>{{ content.investment_body }}</p>
              <p>{{ content.investment_extra }}</p>
            </div>
          </div>
        </div>
      </section>

      <section appSiteSection="home.owner" id="proprietarios" class="section owner">
        <div class="container owner-box">
          <div>
            <span class="eyebrow">{{ content.owner_label }}</span>
            <h2>{{ content.owner_title }}</h2>
            <p>{{ content.owner_body }}</p>
          </div>
          <button type="button" class="btn btn-primary" (click)="saleDialog.open()">{{ content.owner_button }}</button>
        </div>
      </section>
      <app-footer />
    </div>
  `,
  styles: [`
    .category-shortcuts { display:grid; grid-template-columns:repeat(5,minmax(0,1fr)); margin-top:28px; border-top:1px solid #ffffff24; border-bottom:1px solid #ffffff24; }
    .category-shortcuts a { min-height:88px; display:flex; gap:12px; align-items:center; padding:18px 16px; border-right:1px solid #ffffff24; font-size:.9rem; }
    .category-shortcuts a:last-child { border-right:0; }
    .category-shortcuts svg { width:30px; height:30px; flex-shrink:0; color:#d2bc8c; }
    .category-shortcuts a:hover { background:#ffffff08; }
    .category-shortcuts a:focus-visible { outline:2px solid #d2bc8c; outline-offset:-3px; }
    .shortcut-arrow { margin-left:auto; color:#c7b38b; }
    .catalog-summary { font-variant-numeric:tabular-nums; }
    .stock-summary { font-size:.85rem!important; }
    @media(max-width:700px) {
      .category-shortcuts { display:flex; overflow-x:auto; scroll-snap-type:x proximity; }
      .category-shortcuts a { flex:0 0 145px; min-height:80px; padding:14px 12px; scroll-snap-align:start; }
      .shortcut-arrow { display:none; }
    }
    .hero {
      position: relative;
      isolation: isolate;
      min-height: clamp(380px, 55vw, 610px);
      display: grid;
      align-items: center;
      padding: 88px 0 42px;
      background:
        linear-gradient(180deg, rgba(17, 20, 23, 0.12), rgba(17, 20, 23, 0.24) 58%, #0d1013 100%),
        linear-gradient(90deg, rgba(17, 20, 23, 0.54), rgba(17, 20, 23, 0.14) 40%, rgba(17, 20, 23, 0) 68%),
        url('/assets/hero-joao-pessoa.jpg') center/cover;
    }

    .hero-slide {
      position: absolute; inset: 0; z-index: 0;
      background-size: cover; background-position: center;
      opacity: 0; transition: opacity .65s ease; pointer-events: none;
    }
    .hero-slide.visible { opacity: 1; }
    .hero-slide::after { content: ''; position: absolute; inset: 0; background: linear-gradient(90deg, rgba(10,20,26,.68), rgba(10,20,26,.12) 75%), linear-gradient(0deg, rgba(10,20,26,.75), transparent 65%); }
    .hero > .container, .hero-controls { position: relative; z-index: 1; }
    .owner-hero-cta { justify-self:start; max-width:100%; border:1px solid #ffffff50; border-radius:28px; background:#f5f5f5; color:#111417; padding:14px 20px; font-weight:800; box-shadow:0 6px 28px #0006; white-space:normal; }
    .hero-controls { display:flex; justify-content:center; align-items:center; gap:18px; z-index:2; }
    .hero-controls button { border:1px solid #aaa; background:#171c20c9; color:white; border-radius:50%; width:40px; height:40px; font-size:26px; }
    .hero-content {
      display: grid;
      gap: 16px;
      width: min(560px, calc(100% - 48px));
      max-width: 560px;
      transform: none;
      margin-left: clamp(24px, 3.5vw, 60px);
      margin-right: auto;
      text-shadow: 0 2px 18px rgba(0, 0, 0, 0.34);
    }

    h1 {
      max-width: 560px;
      margin: 0;
      font-size: clamp(1.9rem, 2.75vw, 2.7rem);
      line-height: 1.12;
    }

    .hero p {
      max-width: 560px;
      margin: 0;
      color: rgba(245, 245, 245, 0.78);
      font-size: 1rem;
      line-height: 1.65;
    }


    .search-section { padding: 36px 0 24px; background: #181c20; }
    .search-section h2 { margin:0 0 6px; color:#f5f5f5; font-size:clamp(1.45rem,2.3vw,2rem); }
    .search-section p { margin:0 0 20px; color:#b8b8b8; line-height:1.5; }
    .featured-section { padding-top: 26px; background:#181c20; }
    .featured-heading { display:flex; align-items:center; justify-content:space-between; gap:16px; }
    .featured-heading .section-title { margin:0; }
    .all-properties { color:#f5f5f5; font-weight:700; white-space:nowrap; text-decoration:underline; text-underline-offset:4px; }
    .all-properties:hover { color:#b8b8b8; }

    .hero .eyebrow {
      color: rgba(245, 245, 245, 0.76);
    }

    .editorial-gallery { display:flex; align-items:center; gap:12px; margin:24px 0; min-width:0; }
    .editorial-gallery figure { flex:1; min-width:0; margin:0; position:relative; }
    .editorial-gallery img { display:block; width:100%; aspect-ratio:16/9; object-fit:cover; border-radius:9px; }
    .editorial-gallery figcaption { position:absolute; bottom:0; left:0; right:0; padding:14px; background:linear-gradient(transparent,rgba(0,0,0,.85)); color:white; }
    .editorial-gallery button { flex:0 0 36px; height:42px; background:#30363d; border:1px solid #777; color:#fff; border-radius:8px; font-size:24px; }
    .tourism-track { display:grid; grid-auto-flow:column; grid-auto-columns:calc((100% - 36px)/3); gap:18px; overflow-x:auto; scroll-snap-type:x mandatory; padding-bottom:10px; }
    .tourism-slide { margin:0; min-width:0; position:relative; scroll-snap-align:start; }
    .tourism-slide img { display:block; width:100%; aspect-ratio:16/10; object-fit:cover; border-radius:8px; }
    .tourism-slide figcaption { padding:10px 0; color:#ddd; }
    .region-actions { display:none; }
    .region-grid {
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 18px;
      margin-top: 28px;
    }

    .carousel-shell {
      margin-top: 28px;
    }

    .carousel-head {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 16px;
      margin-bottom: 14px;
      min-height: 44px;
    }

    .carousel-head p {
      margin: 0;
    }

    .carousel-actions {
      display: flex;
      gap: 8px;
      flex: 0 0 auto;
    }

    .carousel-btn {
      display: inline-grid;
      place-items: center;
      width: 44px;
      height: 44px;
      border: 1px solid rgba(255, 255, 255, 0.4);
      border-radius: 999px;
      background: rgba(255, 255, 255, 0.07);
      color: #e6e8eb;
      font-size: 1.9rem;
      line-height: 1;
      padding: 3px 0 0;
      transition: background 0.18s ease, transform 0.18s ease;
    }

    .carousel-btn:hover {
      background: rgba(255, 255, 255, 0.14);
      transform: translateY(-1px);
    }

    .carousel-viewport {
      overflow: hidden;
      padding: 4px 0;
    }

    .carousel-track {
      display: flex;
      transition: transform 0.45s cubic-bezier(0.22, 1, 0.36, 1);
      will-change: transform;
    }

    .carousel-slide {
      flex: 0 0 25%;
      padding-right: 18px;
      min-width: 0;
    }

    .carousel-dots {
      display: flex;
      justify-content: center;
      gap: 8px;
      margin-top: 16px;
    }

    .carousel-dots button {
      width: 8px;
      height: 8px;
      border: 0;
      border-radius: 999px;
      background: rgba(255, 255, 255, 0.26);
      padding: 0;
      transition: width 0.2s ease, background 0.2s ease;
    }

    .carousel-dots button.active {
      width: 26px;
      background: #ffffff;
    }

    .regions {
      background: #181c20;
    }

    .region-card {
      overflow: hidden;
    }

    .region-card div {
      padding: 18px;
    }

    .region-card h3,
    .owner h2 {
      margin: 0 0 10px;
    }

    .region-card p,
    .text-card p,
    .owner p {
      color: #b8b8b8;
      line-height: 1.75;
    }

    .split,
    .owner-box {
      display: grid;
      grid-template-columns: 1.15fr 0.85fr;
      gap: 28px;
      align-items: center;
    }

    .text-card,
    .owner-box {
      padding: 28px;
    }

    .owner-box {
      border: 1px solid rgba(255, 255, 255, 0.2);
      border-radius: 8px;
      background: linear-gradient(135deg, rgba(255, 255, 255, 0.08), rgba(255, 255, 255, 0.025));
    }

    @media (max-width: 900px) {
      .split,
      .owner-box {
        grid-template-columns: 1fr;
      }

      .carousel-slide {
        flex-basis: 50%;
        padding-right: 8px;
      }

      .carousel-head { align-items:center; gap:8px; }
      .region-actions { display:flex; justify-content:flex-end; margin-top:12px; }
      .region-grid { grid-auto-flow:column; grid-template-columns:none; grid-auto-columns: min(82%, 340px); overflow-x:auto; scroll-snap-type:x mandatory; padding-bottom:10px; }
      .region-card { scroll-snap-align:start; }
      .tourism-track { grid-auto-columns: min(85%, 420px); gap:12px; }


      .hero {
        min-height: 390px;
        padding: 50px 0 34px;
        background-position: 34% center;
      }

      .hero-content {
        width: calc(100% - 32px);
        max-width: 700px;
        transform: none;
        margin-left: 16px;
        margin-right: 16px;
      }

      .hero-content { background: none; border-radius: 0; padding: 0; }
      .owner-hero-cta {
        width: 55vw;
        max-width: min(240px, 100%);
        min-height: 48px;
        padding: 8px 12px;
        font-size: 12px;
        font-weight: 600;
        line-height: 1.25;
        text-align: left;
      }
      .search-section { padding: 28px 0 14px; }
      .featured-section { padding-top: 18px; }
      .featured-heading { align-items:flex-start; flex-wrap:wrap; }
      .all-properties { font-size:.85rem; }
    }

    @media (max-width: 340px) { .carousel-slide { flex-basis:100%; padding-right:0; } }
    @media (min-width: 901px) and (max-width: 1120px) {
      .carousel-slide {
        flex-basis: 50%;
      }
    }
  `],
})
export class HomeComponent implements OnInit {
 readonly site=inject(SiteContentService);
  readonly saleDialog = inject(SaleDialogService);
  private readonly propertyService = inject(PropertyService);

  readonly mediaUrl = mediaUrl;
  content: HomeContent = {hero_title:'Imóveis em João Pessoa e região.',hero_subtitle:'Encontre apartamentos, casas e terrenos por localização e faixa de preço.',featured_label:'Seleção SERVE',featured_title:'Imóveis em destaque',regions_label:'Localização importa',regions_title:'Regiões mais procuradas',investment_label:'Investir em João Pessoa',investment_title:'Orla, qualidade de vida e valorização em uma capital em movimento.',investment_body:'João Pessoa combina bairros consolidados, novas frentes de desenvolvimento e uma relação rara entre praia, serviços e tranquilidade urbana.',investment_extra:'A SERVE organiza essa leitura para quem quer decidir com segurança: localização, liquidez, padrão do imóvel e momento de mercado.',owner_label:'Para proprietários',owner_title:'Quer vender ou alugar seu imóvel?',owner_body:'Envie as informações do imóvel e converse com nossa equipe.',owner_button:'Falar com a SERVE'};
  heroIndex = 0;
  tourismImages: SectionImage[] = [];
  investmentImages: SectionImage[] = [];
  tourismIndex = 0;
  investmentIndex = 0;
  private touchX = 0;
  extraCarousels: PropertyCarousel[] = [];
  extraIndexes: Record<number,number> = {};
  featured: Property[] = [];
  totalPublicProperties: number | null = null;
  totalCatalogUnits = 0;
  confirmedUnits: number | null = null;
  checkedProjects = 0;
  readonly categories = [
    {value:'apartamento',label:'Apartamentos',icon:'M7 28V4h18v24M12 9h2m4 0h2m-8 6h2m4 0h2m-8 6h2m4 0h2M4 28h24'},
    {value:'casa',label:'Casas',icon:'M3 15 16 4l13 11M7 12v16h18V12M13 28V18h6v10'},
    {value:'terreno',label:'Áreas e lotes',icon:'m3 22 11-14 15 5-10 15L3 22Zm11-14 5 20M3 22l26-9'},
    {value:'flat',label:'Flats',icon:'M5 28V5h22v23M10 10h4v5h-4zm9 0h3v5h-3zM10 21h12M3 28h26'},
    {value:'comercial',label:'Comerciais',icon:'M5 28V13h22v15M3 13l3-8h20l3 8H3Zm8 15V18h10v10'},
  ];
  regions: Region[] = [];
  banners: Banner[] = [];
  loadingFeatured = true;
  featuredIndex = 0;
  fallbackRegionImage = 'https://images.unsplash.com/photo-1500530855697-b586d89ba3ee?auto=format&fit=crop&w=1000&q=80';

  get visibleFeaturedCount(): number {
    if (typeof window === 'undefined') {
      return 4;
    }
    if (window.innerWidth <= 340) return 1;
    if (window.innerWidth <= 900) return 2;
    if (window.innerWidth <= 1120) {
      return 2;
    }
    return 4;
  }

  get carouselTransform(): string {
    return `translateX(-${this.featuredIndex * (100 / this.visibleFeaturedCount)}%)`;
  }

  get carouselDots(): number[] {
    return Array.from({ length: this.maxFeaturedIndex + 1 }, (_, index) => index);
  }

  constructor(){effect((onCleanup)=>{
    const document=this.site.document();this.content=document.home;
    this.banners=document.banners.filter(row=>row.ativo).sort((a,b)=>a.ordem-b.ordem);
    this.regions=document.regions.filter(row=>row.ativo).slice(0,6);
    this.extraCarousels=document.carousels.filter(row=>row.ativo);
    this.tourismImages=document.section_images.filter(row=>row.active && row.section==='tourism').sort((a,b)=>a.position-b.position);
    this.investmentImages=document.section_images.filter(row=>row.active && row.section==='investment').sort((a,b)=>a.position-b.position);
    this.heroIndex=Math.min(this.heroIndex,Math.max(0,this.banners.length-1));this.tourismIndex=Math.min(this.tourismIndex,Math.max(0,this.tourismImages.length-1));this.investmentIndex=Math.min(this.investmentIndex,Math.max(0,this.investmentImages.length-1));
    const seconds=Number(this.site.text('home','hero_interval_seconds'));
    const interval=Number.isInteger(seconds)&&seconds>=1&&seconds<=60?seconds:3;
    if(this.banners.length>1){
      const timer=setInterval(()=>this.moveHero(1),interval*1000);
      onCleanup(()=>clearInterval(timer));
    }
  });}
  ngOnInit(): void {
    this.propertyService.publicSummary().subscribe({
      next: (response) => { this.totalPublicProperties = response.anuncios; this.totalCatalogUnits = response.unidades_catalogadas; this.confirmedUnits = response.unidades_disponiveis_confirmadas; this.checkedProjects = response.empreendimentos_com_estoque_conferido; },
      error: () => (this.totalPublicProperties = null),
    });
    this.propertyService.getFeaturedProperties().subscribe({
      next: (response) => {
        this.featured = response.results;
        this.featuredIndex = 0;
        this.loadingFeatured = false;
      },
      error: () => {
        this.loadingFeatured = false;
      },
    });
  }

  scrollRegions(track: HTMLElement, direction: number): void {
    const first = track.firstElementChild as HTMLElement | null;
    const gap = Number.parseFloat(getComputedStyle(track).columnGap) || 0;
    track.scrollBy({left: direction * ((first?.offsetWidth || track.clientWidth) + gap), behavior:'smooth'});
  }

  regionImage(region: Region): string {
    return typeof region.imagem === 'string' && region.imagem ? mediaUrl(region.imagem) : this.fallbackRegionImage;
  }

  extraTransform(carousel: PropertyCarousel): string {
    return `translateX(-${(this.extraIndexes[carousel.id] || 0) * (100 / this.visibleFeaturedCount)}%)`;
  }

  moveExtra(carousel: PropertyCarousel, delta: number): void {
    const count = carousel.properties?.length || 0;
    const last = Math.max(count - this.visibleFeaturedCount, 0);
    const current = this.extraIndexes[carousel.id] || 0;
    this.extraIndexes[carousel.id] = delta > 0 ? (current >= last ? 0 : current + 1) : (current <= 0 ? last : current - 1);
  }

  moveGallery(section: 'tourism' | 'investment', delta: number): void {
    const images = section === 'tourism' ? this.tourismImages : this.investmentImages;
    if (!images.length) return;
    if (section === 'tourism') this.tourismIndex = (this.tourismIndex + delta + images.length) % images.length;
    else this.investmentIndex = (this.investmentIndex + delta + images.length) % images.length;
  }

  moveHero(delta: number): void {
    if (this.banners.length) this.heroIndex = (this.heroIndex + delta + this.banners.length) % this.banners.length;
  }

  touchStart(event: TouchEvent): void { this.touchX = event.changedTouches[0].screenX; }
  touchEnd(event: TouchEvent): void {
    const movement = event.changedTouches[0].screenX - this.touchX;
    if (Math.abs(movement) > 45) movement < 0 ? this.nextFeatured() : this.previousFeatured();
  }

  touchExtra(event: TouchEvent, carousel: PropertyCarousel): void {
    const movement = event.changedTouches[0].screenX - this.touchX;
    if (Math.abs(movement) > 45) this.moveExtra(carousel, movement < 0 ? 1 : -1);
  }

  @HostListener('window:resize')
  onResize(): void {
    this.featuredIndex = Math.min(this.featuredIndex, this.maxFeaturedIndex);
    for (const carousel of this.extraCarousels)
      this.extraIndexes[carousel.id] = Math.min(this.extraIndexes[carousel.id] || 0, Math.max((carousel.properties?.length || 0) - this.visibleFeaturedCount, 0));
  }

  nextFeatured(): void {
    this.featuredIndex = this.featuredIndex >= this.maxFeaturedIndex ? 0 : this.featuredIndex + 1;
  }

  previousFeatured(): void {
    this.featuredIndex = this.featuredIndex <= 0 ? this.maxFeaturedIndex : this.featuredIndex - 1;
  }

  goToFeatured(index: number): void {
    this.featuredIndex = Math.min(index, this.maxFeaturedIndex);
  }

  private get maxFeaturedIndex(): number {
    return Math.max(this.featured.length - this.visibleFeaturedCount, 0);
  }
}
