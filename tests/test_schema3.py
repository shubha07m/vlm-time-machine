"""Approved transition contract: strict structure, consistency and pixel screening."""
import json
import unittest

from PIL import Image
from scripts import vlm_harness as h


def answer(count=2):
    aliases = h.image_aliases(count)
    return dict(transitions=[dict(from_image_id=a, to_image_id=b,
        evidence=[dict(image_id=a, description='Bare branches.'), dict(image_id=b, description='Green leaves.')],
        suitability='good', limitation_tags=[],
        persistent_elements=[dict(description='Tower.', image_ids=[a, b])],
        change_present='yes', change_types=['vegetation'],
        temporal_interpretation='Visible leaf development is consistent with seasonal change.',
        uncertainty='Timing between observations is unknown.', caption='Branches become leafy.')
        for a, b in zip(aliases, aliases[1:])])


class Schema3Tests(unittest.TestCase):
    def test_active_identity_and_valid_variable_windows(self):
        self.assertEqual((h.VERSION, h.OUTPUT_SCHEMA_VERSION), ('temporal-v4', 3))
        for count in (2, 4, 21):
            h.validate(answer(count), h.image_aliases(count))

    def test_key_order_instruction_not_validation_constraint(self):
        value = answer()
        value['transitions'][0] = dict(reversed(list(value['transitions'][0].items())))
        h.validate(value, ['I01', 'I02'])
        self.assertIn('Duration should influence reasoning, not dictate conclusions.', h.SYSTEM)

    def test_every_field_required_and_no_extras_or_null(self):
        for field in answer()['transitions'][0]:
            for operation in ('missing', 'null'):
                v = answer(); t = v['transitions'][0]
                if operation == 'missing': t.pop(field)
                else: t[field] = None
                with self.subTest(field=field, operation=operation), self.assertRaises(ValueError):
                    h.validate(v, ['I01', 'I02'])
        for v in (dict(answer(), schema_version=3), dict(answer(), image_ids=['I01','I02'])):
            with self.assertRaises(ValueError): h.validate(v, ['I01', 'I02'])

    def test_character_limits_types_and_empty_policy(self):
        for field, maximum in [('temporal_interpretation',200), ('uncertainty',200), ('caption',160)]:
            for value in ('x'*(maximum+1), 1, [], {}):
                v=answer();v['transitions'][0][field]=value
                with self.subTest(field=field,value=value), self.assertRaises(ValueError): h.validate(v,['I01','I02'])
            v=answer();v['transitions'][0][field]='x'*maximum;h.validate(v,['I01','I02'])
        v=answer();v['transitions'][0]['uncertainty']='';h.validate(v,['I01','I02'])
        for field in ('temporal_interpretation','caption'):
            v=answer();v['transitions'][0][field]='  '
            with self.assertRaises(ValueError):h.validate(v,['I01','I02'])

    def test_evidence_exact_structure_order_and_limits(self):
        for mutation in (lambda e:e.pop(), lambda e:e.append(e[0]), lambda e:e.reverse(),
                         lambda e:e[0].update(image_id='I03'), lambda e:e[0].update(extra=1),
                         lambda e:e[0].update(description='x'*201), lambda e:e[0].update(description=' '),
                         lambda e:e.__setitem__(1,'I02')):
            v=answer();mutation(v['transitions'][0]['evidence'])
            with self.assertRaises(ValueError):h.validate(v,['I01','I02'])
        v=answer();v['transitions'][0]['evidence'][0]['description']='x'*200;h.validate(v,['I01','I02'])

    def test_persistent_limits_and_endpoints(self):
        for mutation in (lambda p:p[0].update(description='x'*101), lambda p:p[0].update(description=''),
                         lambda p:p[0].update(image_ids=['I01']), lambda p:p[0].update(image_ids=['I02','I01']),
                         lambda p:p[0].update(extra=1), lambda p:p.extend([p[0]]*3)):
            v=answer();mutation(v['transitions'][0]['persistent_elements'])
            with self.assertRaises(ValueError):h.validate(v,['I01','I02'])
        v=answer();v['transitions'][0]['persistent_elements']*=3;h.validate(v,['I01','I02'])

    def test_enums_unique_limits_and_cross_field_consistency(self):
        for field, values in [('suitability',['bad',True,[]]),('change_present',['maybe',False,{}]),
            ('limitation_tags',[['bad'],['other','other'],['other']*7,'other']),
            ('change_types',[['seasonal'],['vegetation']*2,['vegetation','water_ice','other','built_environment'],'other'])]:
            for value in values:
                v=answer();v['transitions'][0][field]=value
                with self.subTest(field=field,value=value),self.assertRaises(ValueError):h.validate(v,['I01','I02'])
        for change in [dict(change_types=[]),dict(change_present='no'),dict(change_present='indeterminate'),
                       dict(suitability='limited'),dict(suitability='unsuitable')]:
            v=answer();v['transitions'][0].update(change)
            with self.assertRaises(ValueError):h.validate(v,['I01','I02'])
        for status in ('limited','unsuitable'):
            v=answer();t=v['transitions'][0];t.update(suitability=status,limitation_tags=['low_overlap'],
                change_present='indeterminate',change_types=[],persistent_elements=[])
            h.validate(v,['I01','I02']);t['uncertainty']=' '
            with self.assertRaises(ValueError):h.validate(v,['I01','I02'])

    def test_exact_adjacent_order_and_canonical_text_safety(self):
        for mutation in (lambda ts:ts.reverse(),lambda ts:ts.pop(),lambda ts:ts.append(ts[0]),
                         lambda ts:ts[0].update(to_image_id='I03'),lambda ts:ts[0].update(from_image_id='I02')):
            v=answer(3);mutation(v['transitions'])
            with self.assertRaises(ValueError):h.validate(v,['I01','I02','I03'])
        v=answer();v['transitions'][0]['caption']='I01'
        result=h.parse_response(json.dumps(v),{'I01':'canonical-a','I02':'canonical-b'})
        self.assertTrue(result['valid']);t=result['output']['transitions'][0]
        self.assertEqual(t['caption'],'I01');self.assertEqual(t['evidence'][0]['image_id'],'canonical-a')
        self.assertEqual(t['persistent_elements'][0]['image_ids'],['canonical-a','canonical-b'])

    def test_strict_json_never_repairs(self):
        for raw in ('```json\n{}\n```','{"transitions":[],"transitions":[]}','{"x":NaN}','[1]','{'):
            self.assertFalse(h.parse_response(raw,{'I01':'a','I02':'b'})['valid'])

    def test_frame_quality_uniform_dark_and_informative(self):
        from scripts.infer import frame_quality
        for color in ('black','white','red'):
            self.assertEqual(frame_quality(Image.new('RGB',(32,32),color))['status'],'confirmed_blank')
        dark=Image.new('RGB',(32,32),(1,1,1));dark.putpixel((4,4),(12,12,12))
        self.assertEqual(frame_quality(dark)['status'],'usable')
        low=Image.new('RGB',(32,32),(30,30,30));low.putpixel((4,4),(31,31,31))
        self.assertEqual(frame_quality(low)['status'],'suspected_low_information')
        self.assertEqual(frame_quality(Image.linear_gradient('L').convert('RGB'))['status'],'usable')
