from copy import deepcopy
from django.test import SimpleTestCase
from .publication_readiness import evaluate_mga


class MGARemoteTests(SimpleTestCase):
    def data(self):
        fields = dict(empreendimento='Soho', unidade='106', torre='', tipo='apartamento', finalidade='venda',
                      valor='909517.51', area_informada='41.54', quartos=1, construtora='MGA Construções', cidade='', bairro='')
        unit = {'fields': fields, 'raw': {'reference_id': 'BASE-02:soho:comercial'},
                'warnings': ['CAMPO_PENDENTE:cidade', 'CAMPO_PENDENTE:bairro']}
        remote = {**fields, 'id': 202, 'cidade': 'João Pessoa', 'bairro': 'Tambaú', 'logradouro': 'Av. NS Dos Navegantes', 'status': 'rascunho',
                  'imagens': [{'id': i, 'imagem': f'https://example.test/media/{i}.jpg', 'legenda': 'Fachada' if i<2 else 'Área de lazer',
                               'ordem': i, 'imagem_capa': i==0} for i in range(6)]}
        review={str(i): {'approved': True, 'url': f'https://example.test/media/{i}.jpg', 'sha256': 'a'*64} for i in range(6)}
        return unit, remote, review

    def test_existing_mga_contract_accepts_informed_area_without_inventing_nature(self):
        unit, remote, review=self.data(); before=deepcopy(unit)
        result=evaluate_mga(unit,remote,source_verified=True,media_review=review,current_admin=True)
        self.assertTrue(result['eligible'],result)
        self.assertEqual(unit,before)
        self.assertNotIn('area_total',remote)
        self.assertNotIn('privativa',result['public_copy']['descricao'])

    def test_no_policy_exception_for_price_area_availability_or_unreviewed_photos(self):
        for failure in ('price','area','unavailable','explicit-reserved','media','source'):
            unit,remote,review=self.data()
            if failure=='price':remote['valor']='1.00'
            if failure=='area':remote['area_informada']='1.00'
            if failure=='unavailable':unit['warnings'].append('UNIDADE_NAO_DISPONIVEL')
            if failure=='explicit-reserved':unit['raw']['situacao']='Reservado'
            if failure=='media':review={}
            result=evaluate_mga(unit,remote,source_verified=failure!='source',media_review=review,current_admin=True)
            self.assertFalse(result['eligible'],(failure,result))

    def test_moss_does_not_inherit_mga_contract(self):
        unit,remote,review=self.data();unit['raw']['reference_id']='05:moss:comercial'
        self.assertFalse(evaluate_mga(unit,remote,source_verified=True,media_review=review,current_admin=True)['eligible'])
