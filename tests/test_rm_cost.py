import unittest
from dataclasses import replace
from test_rm_i1_foundation import obs, key, MID, END, K, SETTINGS
from test_rm_capacity import demand, V, CAT, POL
from resource_management import Unit, Tariff, CostEstimate, ContractError
from resource_management.contracts import MAX_INT
from resource_management.capacity import (Metric as M, TariffLine, Pricing, FreeStatus as F,
    estimate_cost, decimal_price_to_micros, ChargeProjection, ChargeState as C, summarize_charges)


def line(metric=M.INPUT_TOKENS,price=0,currency='USD',denominator=1,state=K.KNOWN,**kw):
    from resource_management.capacity import metric_unit
    return TariffLine(metric,Tariff(CostEstimate(obs(state,price,Unit.COST_MICROS,**kw),currency),metric_unit(metric),denominator))

def pricing(*lines,**kw):
    data=dict(resource=key(),version=V,settings_digest=SETTINGS,catalog_revision=CAT,policy_revision=POL,source_ref='pricing-fixture',lines=lines)
    data.update(kw);return Pricing(**data)

def quote(p,d=None,metrics=(M.INPUT_TOKENS,M.OUTPUT_TOKENS),now=MID):
    return estimate_cost(d or demand(),p,required_metrics=metrics,catalog_revision=CAT,policy_revision=POL,as_of=now)

class CostTests(unittest.TestCase):
    def test_decimal_exact_ceiling(self):
        self.assertEqual(decimal_price_to_micros('0.000000001'),1)
        self.assertEqual(decimal_price_to_micros('0.123456'),123456)
        self.assertEqual(decimal_price_to_micros('1.0000001'),1000001)
        self.assertEqual(decimal_price_to_micros('0'),0)
        for value in (0.0,True,'NaN','1e-3','-1','1,0','9999999999999999'):
            with self.assertRaises(ContractError): decimal_price_to_micros(value)

    def test_rounding_each_component(self):
        p=pricing(line(price=3,denominator=7),line(M.OUTPUT_TOKENS,price=2,denominator=9))
        x=quote(p);self.assertEqual(x.amounts[0].amount_micros,10)
        self.assertEqual((x.state,x.free_only),(K.ESTIMATED,F.NOT_FREE))
        self.assertEqual(x,quote(pricing(*reversed(p.lines))))

    def test_free_only_requires_complete_known_zero(self):
        zero=pricing(line(),line(M.OUTPUT_TOKENS))
        self.assertEqual(quote(zero).free_only,F.CONFIRMED_FREE)
        for p in (pricing(line()),pricing(line(),line(M.OUTPUT_TOKENS,None,state=K.UNKNOWN)),
                  pricing(line(),line(M.OUTPUT_TOKENS,None,state=K.NOT_APPLICABLE)),
                  pricing(line(),line(M.OUTPUT_TOKENS,0,state=K.ESTIMATED)),
                  pricing(line(),line(M.OUTPUT_TOKENS,0,valid_until=None))):
            self.assertEqual(quote(p).free_only,F.UNKNOWN)
        self.assertEqual(quote(zero,now=END).free_only,F.UNKNOWN)
        self.assertEqual(quote(zero,demand(output_tokens=K.UNKNOWN)).free_only,F.UNKNOWN)
        self.assertEqual(quote(pricing(line(),line(M.OUTPUT_TOKENS,1)),demand(output_tokens=0)).free_only,F.NOT_FREE)

    def test_identity_policy_and_variant(self):
        p=pricing(line(),line(M.OUTPUT_TOKENS))
        for q in (replace(p,resource=key(native='model-B')),replace(p,policy_revision='other'),replace(p,catalog_revision='other')):
            self.assertEqual(quote(q).free_only,F.UNKNOWN)
        k=key('openrouter','model-paid');self.assertEqual(quote(replace(p,resource=k),demand(k)).free_only,F.NOT_FREE)
        k=key('openrouter','model-paid:free');self.assertEqual(quote(replace(p,resource=k),demand(k)).free_only,F.CONFIRMED_FREE)

    def test_missing_cost_not_zero_currency_distinct(self):
        x=quote(pricing(line(price=1,currency='USD'),line(M.OUTPUT_TOKENS,price=2,currency='EUR')))
        self.assertEqual([(a.currency,a.amount_micros) for a in x.amounts],[('EUR',40),('USD',10)])
        x=quote(pricing(line(price=1)))
        self.assertEqual((x.state,x.amounts[0].amount_micros,x.amounts[0].numeric_subtotal_micros),(K.UNKNOWN,None,10))
        with self.assertRaises(ContractError): quote(pricing(line(M.TOTAL_TOKENS),line()))
        with self.assertRaises(ContractError): quote(pricing(line(price=MAX_INT),line(M.OUTPUT_TOKENS)))
        with self.assertRaises(ContractError): quote(pricing(line()),metrics=())

    def test_charge_projection_not_ledger(self):
        def c(ref,state,amount,knowledge=K.KNOWN,currency='USD'):
            return ChargeProjection('ledger-fixture',ref,state,CostEstimate(obs(knowledge,amount,Unit.COST_MICROS,valid_until=None),currency))
        a=c('a',C.SETTLED,3); b=c('b',C.RESERVED,5); u=c('c',C.UNCERTAIN,7); missing=c('d',C.UNCERTAIN,None,K.UNKNOWN)
        entries=(a,a,b,u,missing,c('e',C.SETTLED,0,currency='EUR'))
        x=summarize_charges(entries,as_of=MID)
        self.assertEqual(x,summarize_charges(tuple(reversed(entries)),as_of=MID))
        by={(i.currency,i.state):i for i in x}
        self.assertEqual(by[('USD',C.SETTLED)].amount_micros,3)
        self.assertEqual(by[('USD',C.RESERVED)].amount_micros,5)
        self.assertEqual((by[('USD',C.UNCERTAIN)].amount_micros,by[('USD',C.UNCERTAIN)].numeric_subtotal_micros),(None,7))
        with self.assertRaises(ContractError): summarize_charges((a,replace(a,state=C.UNCERTAIN)),as_of=MID)

    def test_price_settings_mismatch(self):
        self.assertEqual(quote(pricing(line(),line(M.OUTPUT_TOKENS)),demand(settings_digest='c'*64)).free_only,F.UNKNOWN)

    def test_quote_expiry_is_earliest_tariff(self):
        cut='2026-01-01T00:00:00.75Z'
        p=pricing(line(),line(M.OUTPUT_TOKENS,0,valid_until=cut))
        self.assertEqual(quote(p).valid_until,'2026-01-01T00:00:00.750000Z')
        self.assertEqual(quote(p,now=cut).free_only,F.UNKNOWN)
