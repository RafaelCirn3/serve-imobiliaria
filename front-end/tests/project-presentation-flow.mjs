import assert from 'node:assert/strict';

export async function projectPresentationFlow(page, context, base, fixture, name) {
  const token = await page.evaluate(() => localStorage.getItem('serve_access_token'));
  const headers = {Authorization:`Bearer ${token}`};
  const created = await context.request.post(`${base}/api/admin/imoveis/`, {headers, data:{
    titulo:`Residencial Horizonte ${name}`,empreendimento:`Residencial Horizonte ${name}`,origem_comercial:'Fonte teste',
    agrupar_publicacao:true,unidade:'101',descricao:'Descrição da unidade',tipo:'apartamento',finalidade:'venda',
    status:'publicado',cidade:'João Pessoa',bairro:'Bessa',valor:'527286.81',quartos:2,area_privativa:'62.50'
  }});
  assert.equal(created.status(),201,await created.text());
  const property = await created.json();
  const url = `${base}/api/admin/imoveis/${property.id}/conteudo-empreendimento/`;
  const saved = await context.request.patch(url,{headers,data:{
    descricao:'Um endereço no Bessa, com espaços de convivência e arquitetura voltada ao conforto.',
    descricao_aprovada:true,descricao_fonte:{arquivo_id:'fixture-book',sha256:'a'.repeat(64),paginas:[4]},
    unidades_disponiveis:12,estoque_aprovado:true,estoque_fonte_sha256:'b'.repeat(64),
    estoque_conferido_em:new Date(Date.now()-60000).toISOString(),estoque_valido_ate:new Date(Date.now()+3600000).toISOString()
  }});
  assert.equal(saved.status(),200,await saved.text());
  for(let i=0;i<10;i++) {
    const uploaded = await context.request.post(`${base}/api/admin/imoveis/${property.id}/imagens/`,{
      headers,multipart:{imagens:{name:`project-${i}.jpg`,mimeType:'image/jpeg',buffer:fixture},
        legenda:i===0?'Fachada do empreendimento':i===1?'Vista panorâmica':i===2?'Piscina':'Área de lazer'}});
    assert.equal(uploaded.status(),201,await uploaded.text());
  }
  await page.goto(`${base}/imoveis/imovel-publico-${property.id}`);
  await page.getByText('Um endereço no Bessa, com espaços de convivência e arquitetura voltada ao conforto.',{exact:true}).waitFor();
  assert(await page.getByText('12 unidades disponíveis',{exact:true}).isVisible());
  assert.equal(await page.locator('.thumbs button').count(),10);
  assert.equal(await page.locator('.sale-trigger').count(),0);
  await page.locator('.thumbs button').last().click();
  assert.equal((await page.locator('.gallery-counter').innerText()).trim(),'10 / 10');
  assert(await page.evaluate(()=>document.documentElement.scrollWidth <= innerWidth+1));
  if(process.env.E2E_SCREENSHOTS) await page.screenshot({path:`${process.env.E2E_SCREENSHOTS}/${name}-project.png`,fullPage:true});
  await page.goto(`${base}/admin/imoveis/${property.id}/editar`);
  const preview=page.locator('app-project-preview');
  await preview.getByText(/1 unidades internas reunidas/).waitFor();
  assert(await preview.getByText(/Somente gestão: unidade de referência do preço 101/).isVisible());
  assert(await page.getByText('Publicar um anúncio por empreendimento',{exact:true}).isVisible());
  assert(await page.evaluate(()=>document.documentElement.scrollWidth <= innerWidth+1));
  if(process.env.E2E_SCREENSHOTS) await page.screenshot({path:`${process.env.E2E_SCREENSHOTS}/${name}-project-preview.png`,fullPage:true});
  await page.locator('app-project-content-editor textarea').waitFor();
  const editor=page.locator('app-project-content-editor');
  await editor.locator('textarea').fill('Texto revisado que aguarda nova aprovação.');
  assert.equal(await editor.locator('[formControlName=descricao_aprovada]').isChecked(),false);
  await editor.getByRole('button',{name:'Salvar conteúdo do empreendimento',exact:true}).click();
  await editor.getByText(/Conteúdo salvo/).waitFor();
  const expired=await context.request.patch(url,{headers,data:{estoque_valido_ate:new Date(Date.now()-1000).toISOString(),estoque_aprovado:false}});
  assert.equal(expired.status(),200);
  await page.goto(`${base}/imoveis/imovel-publico-${property.id}`);
  await page.getByText('1 unidade no catálogo',{exact:true}).first().waitFor();
  assert.equal(await page.getByText('12 unidades disponíveis',{exact:true}).count(),0);
  // Cities outside the original service area must be saved and discoverable.
  const nationalTitle=`Apartamento em Recife ${name}`;
  const national=await context.request.post(`${base}/api/admin/imoveis/`,{headers,data:{
    titulo:nationalTitle,descricao:'Cadastro de teste fora da Paraíba.',tipo:'apartamento',
    finalidade:'venda',status:'publicado',cidade:'Recife',uf:'PE',bairro:'Boa Viagem',valor:'450000',area_privativa:'55'
  }});
  assert.equal(national.status(),201,await national.text());
  const savedNational=await national.json();
  assert.equal(savedNational.uf,'PE');
  await page.goto(`${base}/imoveis?cidade=Recife`);
  await page.getByRole('button',{name:/\+ Filtros/}).click();
  await page.locator('app-location-filters select[formControlName=cidade] option[value=Recife]').waitFor({state:'attached'});
  assert.equal(await page.locator('app-location-filters select[formControlName=cidade]').inputValue(),'Recife');
  await page.locator('app-location-filters select[formControlName=bairro] option[value="Boa Viagem"]').waitFor({state:'attached'});
  await page.getByText(nationalTitle,{exact:true}).first().waitFor();
  assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
}
