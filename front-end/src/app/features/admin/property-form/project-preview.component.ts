import { CurrencyPipe } from '@angular/common';
import { Component, Input, OnInit, inject } from '@angular/core';
import { Property } from '@core/models/api.models';
import { propertyFeatures } from '@core/models/property-options';
import { PropertyService } from '@core/services/property.service';

@Component({selector:'app-project-preview',standalone:true,imports:[CurrencyPipe],
  template:`<section class="preview" aria-label="Prévia do anúncio do empreendimento">
    <h2>Prévia do anúncio do empreendimento</h2>
    <p class="notice">Simulação administrativa dos cadastros salvos, incluindo rascunhos. Nada é publicado por esta prévia.</p>
    <button type="button" class="btn btn-secondary" (click)="load()" [disabled]="loading">Atualizar prévia</button>
    @if(error){<p role="status">{{error}}</p>}
    @if(property){
      <article><p>{{property.bairro}} · {{property.cidade}}</p><h3>{{property.titulo}}</h3>
        <strong>@if(property.valor_exibicao != null){A partir de {{number(property.valor_exibicao)|currency:'BRL':'symbol':'1.2-2':'pt-BR'}}}@else{Valor sob consulta}</strong>
        <ul>@for(feature of features;track $index){<li>{{feature}}</li>}</ul>
        <p>{{property.descricao_empreendimento || property.descricao}}</p>
      </article>
      <p class="notice">{{count}} unidades internas reunidas em {{property.agrupado?'um anúncio do empreendimento':'um cadastro sem agrupamento'}}.</p>
      @if(reference){<p class="internal">Somente gestão: unidade de referência do preço {{reference}}. Essa identificação não faz parte da apresentação pública.</p>}
    }
  </section>`,
  styles:[`.preview{margin-top:24px;padding:22px;border:1px solid #cdd7dd;border-radius:6px;background:#fff;color:#24313a}.preview h2{font-size:1.2rem;margin:0 0 12px}.preview h3{font:400 1.7rem Georgia,serif}.preview p,.preview li{line-height:1.6;overflow-wrap:anywhere}.notice,.internal{font-size:.85rem;color:#5d6c76}.preview article{border-block:1px solid #e0e5e8;margin:18px 0;padding:16px 0}.preview strong{font-size:1.3rem}.internal{padding:12px;background:#f0f3f4}`]})
export class ProjectPreviewComponent implements OnInit {
  @Input({required:true}) propertyId!:string;
  private readonly service=inject(PropertyService);
  property:Property|null=null; count=0;reference:string|null=null;loading=false;error='';
  get features(){return this.property?propertyFeatures(this.property):[];}
  number(value:string|number){return Number(value);}
  ngOnInit(){this.load();}
  load(){this.loading=true;this.error='';this.service.projectPreview(this.propertyId).subscribe({next:data=>{this.property=data.publicacao;this.count=data.gestao.unidades_cadastradas;this.reference=data.gestao.unidade_preco_referencia;this.loading=false;},error:()=>{this.loading=false;this.error='Não há cadastros ativos salvos para esta prévia.';}});}
}
