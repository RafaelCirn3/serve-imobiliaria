import { Component, Input, OnInit, inject } from '@angular/core';
import { FormBuilder, ReactiveFormsModule } from '@angular/forms';
import { PropertyService } from '@core/services/property.service';

@Component({
  selector:'app-project-content-editor', standalone:true, imports:[ReactiveFormsModule],
  template:`
    <section class="project-editor" aria-labelledby="project-content-title">
      <h2 id="project-content-title">Apresentação do empreendimento</h2>
      <p>Conteúdo compartilhado pelos anúncios deste empreendimento. Preços e áreas das unidades são preservados.</p>
      @if (available) {
        <div class="book-import">
          <label>Páginas do book <input #pages value="4" aria-label="Páginas do book" placeholder="Ex.: 4,5"></label>
          <label class="upload">Importar texto do PDF<input type="file" accept="application/pdf" [disabled]="busy" (change)="importBook($event,pages.value)"></label>
          <small>Selecione até cinco páginas de apresentação. O texto importado precisa ser revisado antes da aprovação.</small>
        </div>
        <form [formGroup]="form" (ngSubmit)="save()">
          <label>Descrição do prédio<textarea rows="7" formControlName="descricao" (input)="form.controls.descricao_aprovada.setValue(false)"></textarea></label>
          <details><summary>Origem da descrição</summary><label>Arquivo da fonte<input formControlName="arquivo" (input)="form.controls.descricao_aprovada.setValue(false)"></label><label>SHA256<input formControlName="sha" (input)="form.controls.descricao_aprovada.setValue(false)"></label><label>Páginas<input formControlName="paginas" (input)="form.controls.descricao_aprovada.setValue(false)"></label></details>
          <label class="check"><input type="checkbox" formControlName="descricao_aprovada">Revisei a descrição e sua correspondência com o empreendimento</label>
          <details><summary>Conferência de disponibilidade</summary>
            <p>Preencha apenas após conciliar as unidades na fonte. Estoque vencido deixa de ser exibido como confirmado.</p>
            <div class="fields"><label>Unidades disponíveis<input type="number" min="0" formControlName="unidades_disponiveis"></label>
            <label>Conferido em<input type="datetime-local" formControlName="estoque_conferido_em"></label>
            <label>Válido até<input type="datetime-local" formControlName="estoque_valido_ate"></label></div>
            <label>SHA256 da tabela conferida<input formControlName="estoque_fonte_sha256"></label>
            <label class="check"><input type="checkbox" formControlName="estoque_aprovado">Conferi a disponibilidade na fonte</label>
          </details>
          <p role="status">{{message}}</p>
          <button class="btn btn-primary" [disabled]="busy" type="submit">{{busy ? 'Processando…' : 'Salvar conteúdo do empreendimento'}}</button>
        </form>
      } @else { <p role="status">{{message}}</p> }
    </section>`,
  styles:[`.project-editor{margin-top:28px;padding:24px;border:1px solid #d9e0e5;border-radius:8px;background:#fff;color:#24313a}.project-editor h2{margin:0 0 10px;font-size:1.3rem}.project-editor p,small{line-height:1.6;color:#5c6c77}form,label{display:grid;gap:8px}form{gap:18px}input,textarea{width:100%;min-width:0;padding:11px;border:1px solid #bcc7ce;border-radius:4px;font:inherit;color:#24313a;background:#fff}textarea{resize:vertical}label{font-size:.86rem}.check{display:flex;align-items:flex-start;gap:10px;line-height:1.5}.check input{width:18px;height:18px;flex-shrink:0}details{border-top:1px solid #dce2e6;padding-top:16px}summary{cursor:pointer;font-weight:600;padding:8px 0}details label{margin-top:12px}.fields{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px}.book-import{display:grid;gap:12px;margin:20px 0;padding:18px;background:#f3f5f5}button{min-height:44px;justify-self:start}@media(max-width:700px){.fields{grid-template-columns:1fr}.project-editor{padding:18px}button{width:100%}}`]
})
export class ProjectContentEditorComponent implements OnInit {
  @Input({required:true}) propertyId!: string;
  private readonly service=inject(PropertyService);
  private readonly fb=inject(FormBuilder);
  available=false; busy=false; message='Carregando conteúdo…';
  readonly form=this.fb.group({descricao:[''],arquivo:[''],sha:[''],paginas:[''],descricao_aprovada:[false],
    unidades_disponiveis:[null as number|null],estoque_fonte_sha256:[''],estoque_conferido_em:[''],estoque_valido_ate:[''],estoque_aprovado:[false]});
  ngOnInit(){this.service.getProjectContent(this.propertyId).subscribe({next:data=>{this.load(data);this.available=true;this.message='';},error:()=>this.message='Salve o imóvel com agrupamento por empreendimento para editar esta apresentação.'});}
  private localDate(value:string){if(!value)return '';const d=new Date(value);return new Date(d.getTime()-d.getTimezoneOffset()*60000).toISOString().slice(0,16);}
  private load(data:any){this.form.patchValue({...data,arquivo:data.descricao_fonte?.arquivo_id||'',sha:data.descricao_fonte?.sha256||'',paginas:(data.descricao_fonte?.paginas||[]).join(','),estoque_conferido_em:this.localDate(data.estoque_conferido_em),estoque_valido_ate:this.localDate(data.estoque_valido_ate)});}
  importBook(event:Event,pages:string){const input=event.target as HTMLInputElement;const file=input.files?.[0];if(!file)return;this.busy=true;this.service.extractBook(this.propertyId,file,pages).subscribe({next:data=>{this.form.patchValue({descricao:data.descricao,arquivo:data.descricao_fonte.arquivo_id,sha:data.descricao_fonte.sha256,paginas:data.descricao_fonte.paginas.join(','),descricao_aprovada:false});this.busy=false;this.message='Texto importado. Revise e remova trechos que não descrevem o prédio antes de aprovar.';},error:()=>{this.busy=false;this.message='Não foi possível ler o PDF. Confira as páginas e o limite de 32 MB.';}});input.value='';}
  save(){const v=this.form.getRawValue();this.busy=true;this.service.saveProjectContent(this.propertyId,{descricao:v.descricao,descricao_aprovada:v.descricao_aprovada,
    descricao_fonte:{arquivo_id:v.arquivo,sha256:v.sha,paginas:(v.paginas||'').split(',').filter(s=>s.trim()).map(Number)},
    unidades_disponiveis:v.unidades_disponiveis,estoque_fonte_sha256:v.estoque_fonte_sha256,estoque_aprovado:v.estoque_aprovado,
    estoque_conferido_em:v.estoque_conferido_em?new Date(v.estoque_conferido_em).toISOString():null,estoque_valido_ate:v.estoque_valido_ate?new Date(v.estoque_valido_ate).toISOString():null
  }).subscribe({next:data=>{this.load(data);this.busy=false;this.message='Conteúdo salvo. Apenas informações aprovadas e estoque dentro da validade aparecem publicamente.';},error:()=>{this.busy=false;this.message='Revise os dados da fonte, as páginas e o período de validade antes de aprovar.';}});}
}
