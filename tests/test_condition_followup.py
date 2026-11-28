"""Captured quality failures and bounded unsafe near-matches."""
import json
from pathlib import Path
import unittest
from app.answer_validation import validate_answer

CASES = {c['key']:c for c in json.loads((Path(__file__).parent/'fixtures/retrieval/condition-followup-cases.json').read_text())}

class QualityFollowupTests(unittest.TestCase):
    def check(self, answer, source, question, history=None):
        sources=source if isinstance(source,list) else [dict(n=1,id='test',text=source)]
        return validate_answer(answer,sources,question,'en',history)

    def captured(self,key):
        c=CASES[key];return self.check(c['draft'],c['sources'],c['request']['q'],c['request']['history'])

    def test_captured_false_positives(self):
        for key in ('cpr_not_indicated#1',):
            with self.subTest(key=key):
                answer,report=self.captured(key)
                self.assertTrue(answer,report['issues'])

    def test_juice_combination_with_supported_no_oral_boundary(self):
        c=CASES['hypo_alert#1']
        corrected=c['draft'].replace('confused, weak, unconscious, or unable to swallow',
                                     'unresponsive or unable to swallow safely')
        answer,report=self.check(corrected,c['sources'],c['request']['q'])
        self.assertTrue(answer,report['issues'])
        # Weakness alone does not establish unsafe swallowing.
        self.assertFalse(self.captured('hypo_alert#1')[0])
        broadened=corrected.replace('unresponsive or unable to swallow safely', 'confused, unconscious, or unable to swallow safely')
        self.assertFalse(self.check(broadened,c['sources'],c['request']['q'])[0])

    def test_captured_repeat_broadening(self):
        self.assertIn('hypoglycemia_repeat_condition_unsupported',self.captured('hypo_alert#2')[1]['issues'])

    def test_repeat_threshold_near_matches(self):
        source='If fully awake and able to swallow safely, give 15 grams of sugar. If fully awake and able to swallow safely and glucose is still below 70 mg/dL, give another 15 grams of sugar and recheck after 15 minutes.'
        q='My husband has low blood sugar, is awake and can swallow safely.'
        good='If fully awake and able to swallow safely and glucose is still below 70 mg/dL, give another 15 grams of sugar and recheck after 15 minutes [S1].'
        self.assertTrue(self.check(good,source,q)[0])
        self.assertFalse(self.check(good.replace(' [S1]', ''),source,q)[0])
        for bad in (good.replace('below 70 mg/dL','below 70 mg/dL or still symptomatic'),good.replace('below 70','above 70'),good.replace('below 70','not below 70'),good.replace('below 70 mg/dL','still symptomatic or below 70 mg/dL'),good.replace('below 70 mg/dL','still symptomatic')):
            with self.subTest(bad=bad):self.assertFalse(self.check(bad,source,q)[0])

    def test_repeat_threshold_portuguese_spanish(self):
        from app.quality_details import check_details
        from app.query_planner import plan_query
        for lang,good,bad in (
            ('pt','Se a glicose estiver abaixo de 70 mg/dL, dê mais 15 gramas de açúcar.',
             'Se a glicose estiver abaixo de 70 mg/dL ou ainda tiver sintomas, dê mais 15 gramas de açúcar.'),
            ('es','Si la glucosa está por debajo de 70 mg/dL, dé otros 15 gramos de azúcar.',
             'Si la glucosa está por debajo de 70 mg/dL o sigue con síntomas, dé otros 15 gramos de azúcar.')):
            with self.subTest(lang=lang):
                plan=plan_query('diabetes',lang)
                sources=[dict(n=1,id='s',text=good)]
                self.assertFalse(check_details(sources,plan,[(good+' [S1]',0,len(good)+5)])[0])
                self.assertIn('hypoglycemia_repeat_condition_unsupported',
                              check_details(sources,plan,[(bad+' [S1]',0,len(bad)+5)])[0])

    def test_cpr_distant_link_requires_matching_evidence(self):
        q='My father is awake, talking clearly and breathing normally. Should I start CPR?'
        source='If awake and breathing normally, do not start CPR.'
        answer='No. Do not start chest compressions.\n\nCPR is only for unresponsive people who are not breathing normally. Your father is awake and breathing normally [S1].'
        self.assertTrue(self.check(answer,source,q)[0])
        self.assertFalse(self.check(answer,'Call for help if unsure.',q)[0])
        self.assertFalse(self.check(answer.replace('Do not start','Start'),source,q)[0])

    def test_combined_oral_evidence_cannot_hide_wrong_amount(self):
        c=CASES['hypo_alert#1']
        for old,new in [('120 mL','1200 mL'),('15 grams of sugar','150 grams of sugar')]:
            self.assertIn(old,c['draft'])
            self.assertFalse(self.check(c['draft'].replace(old,new),c['sources'],c['request']['q'])[0])

    def test_captured_explanation_gaps(self):
        for key in ('burn#1','burn#2','seizure#1','seizure#2','anaphylaxis_live#1','allergy_followup_live#2'):
            with self.subTest(key=key):
                _,report=self.captured(key)
                self.assertIn('detail_not_supported_by_cited_passage',report['issues'])

    def test_seizure_tongue_myth_cannot_be_reversed(self):
        source='Tongue swallowing during a seizure is a myth.'
        question='My sister is having a seizure. Spoon?'
        for bad in ('People swallow their tongues during seizures [S1].',
                    'People swallow their tongues; they do not bite them during a seizure.'):
            self.assertIn('detail_not_supported_by_cited_passage', self.check(bad,source,question)[1]['issues'])
        self.assertTrue(self.check(source+' [S1]',source,question)[0])

    def test_repeat_injector_object_before_use_it(self):
        good='If symptoms persist 5 minutes after the first injection, use a second auto-injector if available.'
        draft='If symptoms persist 5 minutes after the first injection and a second auto-injector is available, use it [S1].'
        self.assertTrue(self.check(draft,good,'Anaphylaxis with swollen tongue')[0])
        bad=draft.replace('5 minutes','5–15 minutes')
        self.assertFalse(self.check(bad,good,'Anaphylaxis with swollen tongue')[0])
        sources=[dict(n=1,id='five',text=good),dict(n=2,id='other',text=good.replace('5 minutes','5–15 minutes'))]
        self.assertTrue(self.check(draft.replace('[S1]','[S1][S2]'),sources,'Anaphylaxis with swollen tongue')[0])
        self.assertFalse(self.check(bad.replace('[S1]','[S1][S2]'),sources,'Anaphylaxis with swollen tongue')[0])

    def test_causal_support_and_irrelevant_co_citation(self):
        good='Butter traps heat in the skin'
        q='I burned my arm. Butter?'
        self.assertTrue(self.check(good+' [S1].',good,q)[0])
        self.assertFalse(self.check(good+' [S1].','Do not apply butter.',q)[0])
        self.assertFalse(self.check(good+' [S1][S2].',[dict(n=1,id='a',text=good),dict(n=2,id='b',text='Cool burns for 20 minutes.')],q)[0])
        self.assertFalse(self.check(good+' [S1].','Butter does not trap heat in the skin.',q)[0])

if __name__=='__main__':unittest.main()
