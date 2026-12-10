from copy import deepcopy
from django.test import SimpleTestCase
from .assisted_resolution import reconcile_locations, resolution_summary


class AssistedLocationTests(SimpleTestCase):
    def evidence(self, text='Endereço do Empreendimento: Rua X - Tirol, NATAL-RN'):
        return {'content_sha256':'a'*64, 'reference':{'id':'test:project'},
            'pages':[{'number':1,'method':'texto','text':text,'words':[],'tables':[],'width':100,'height':100}],
            'units':[{'fields':{'empreendimento':'Projeto','unidade':'101','valor':'123456.78','area_total':'55.00'},'raw':{},'warnings':['FORA_DA_AREA_ATENDIDA','CAMPO_PENDENTE:cidade']}]}

    def proposal(self, **changes):
        return {'id':'location-1','reference':'test:project','source_sha256':'a'*64,'field':'cidade','value':'Natal',
            'page':1,'excerpt':'Cidade do imóvel: Natal','assistance':'ai-assisted','review_state':'reviewed','reviewed_by':'test-reviewer',**changes}

    def test_documented_city_state_and_district_fill_without_commercial_changes(self):
        original=self.evidence();snapshot=deepcopy(original)
        result,events=reconcile_locations(original)
        fields=result['units'][0]['fields']
        self.assertEqual((fields['cidade'],fields['uf'],fields['bairro']),('Natal','RN','Tirol'))
        self.assertEqual(original,snapshot)
        self.assertEqual((fields['valor'],fields['area_total']),('123456.78','55.00'))
        self.assertNotIn('FORA_DA_AREA_ATENDIDA',result['units'][0]['warnings'])
        self.assertEqual(resolution_summary(events)['by_assistance'],{'deterministic':4})

    def test_reviewed_ai_complement_tracks_the_actual_deficit(self):
        result,events=reconcile_locations(self.evidence('Cidade do imóvel: Natal'),[self.proposal()])
        self.assertEqual(result['units'][0]['fields']['cidade'],'Natal')
        self.assertEqual(resolution_summary(events)['by_assistance'],{'ai-assisted':1})
        self.assertEqual(result['units'][0]['raw']['resolucoes_localidade'][0]['source_sha256'],'a'*64)
        _,repeated=reconcile_locations(result,[self.proposal()])
        self.assertEqual(resolution_summary(repeated)['fields_filled'],0)

    def test_changed_source_unreviewed_and_nonliteral_values_remain_pending(self):
        for changes,reason in [({'source_sha256':'b'*64},'SOURCE_CHANGED'),({'reviewed_by':''},'REVIEW_REQUIRED'),({'value':'Recife'},'LITERAL_DOCUMENT_EVIDENCE_REQUIRED'),({'field':'valor','value':'1'},'INVALID_FIELD_OR_VALUE')]:
            result,events=reconcile_locations(self.evidence('Cidade do imóvel: Natal'),[self.proposal(**changes)])
            self.assertEqual(events[0]['reason'],reason)
            self.assertNotIn('cidade',result['units'][0]['fields'])

    def test_company_footer_and_conflicting_proposals_do_not_fill_location(self):
        _,events=reconcile_locations(self.evidence('Cidade do imóvel: Natal ou Recife'),[self.proposal(excerpt='Cidade do imóvel: Natal ou Recife'),self.proposal(id='other',value='Recife',excerpt='Cidade do imóvel: Natal ou Recife')])
        self.assertTrue(all(e['reason']=='CONFLICTING_PROPOSALS' for e in events))
        result,_=reconcile_locations(self.evidence('Construtora: Rua X - Tirol, NATAL-RN'))
        self.assertNotIn('cidade',result['units'][0]['fields'])

    def test_existing_location_and_avulso_scope_are_preserved(self):
        evidence=self.evidence('Cidade do imóvel: Natal')
        evidence['units'][0]['fields']['cidade']='Recife'
        result,events=reconcile_locations(evidence,[self.proposal()])
        self.assertEqual(result['units'][0]['fields']['cidade'],'Recife')
        self.assertEqual(events[0]['reason'],'EXISTING_VALUE_PRESERVED')
        evidence['units'][0]['fields']['empreendimento']='Avulsos'
        _,events=reconcile_locations(evidence,[self.proposal()])
        self.assertEqual(events[0]['reason'],'UNIT_SCOPE_REQUIRED')

    def test_multicolumn_fragments_require_literal_ordered_proof(self):
        evidence=self.evidence('Endereço: Rua A\nRegistro X continuação, 137, Cabedelo/PB')
        proposal=self.proposal(field='logradouro',value='Rua A continuação',excerpt=evidence['pages'][0]['text'],value_fragments=['Rua A','continuação'])
        result,events=reconcile_locations(evidence,[proposal])
        self.assertEqual(result['units'][0]['fields']['logradouro'],'Rua A continuação')
        _,events=reconcile_locations(evidence,[{**proposal,'value':'Rua A inventada','value_fragments':['Rua A','inventada']}])
        self.assertEqual(events[-1]['reason'],'LITERAL_DOCUMENT_EVIDENCE_REQUIRED')

    def test_address_parsing_keeps_district_separate_from_number_and_city(self):
        from apps.locations.normalization import location_from_address
        self.assertEqual(location_from_address('Rua X, S/N - MIRAMAR, JOAO PESSOA-PB')['bairro'],'Miramar')
        self.assertEqual(location_from_address('Rua X - BAIRRO CABO BRANCO, JOAO PESSOA-PB')['bairro'],'Cabo Branco')
        self.assertEqual(location_from_address('Rua X - MANAIRA JOAO PESSOA-PB')['cidade'],'João Pessoa')

    def test_group_identity_separates_same_city_name_in_different_states(self):
        from apps.properties.models import Property
        from apps.properties.publications import PublicationPolicy
        p=Property(empreendimento='Residencial',origem_comercial='Fonte',cidade='Bom Jesus',uf='RN',finalidade='venda',agrupar_publicacao=True)
        first=PublicationPolicy.key(p)
        p.uf='PI'
        self.assertNotEqual(PublicationPolicy.key(p),first)
