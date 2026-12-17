"""Synthetic fixture provider for D.4.4. No bank expectations or real network.

All numbers, IDs, table labels, revisions and source URIs are fictional.
Proposals are manually specified stand-ins, NOT actual model outputs.
"""
from copy import deepcopy
from experiments.agent_statistical_profiles import proposal, terminal

COUNTRY = dict(level="country",name="España")
MADRID = dict(name="Comunidad de Madrid")
ANDALUCIA = dict(name="Andalucía")
TOTAL = {"sex":("total",),"age":("total",)}
WOMEN = {"sex":("female",),"age":("total",)}
IPC = {"category":("general",)}
NOMINAL = {"valuation":("current_prices",)}
VOLUME = {"valuation":("volume",)}


def model_proposals():
    # Deliberately separate from expectations; authored reference scenarios.
    return {
        "Q01": proposal(periods=("2025-01-01",),**MADRID),
        "Q02": proposal(periods=("2024-01-01",),**COUNTRY),
        "Q03": proposal(periods=("2025-01-01",),dimensions=WOMEN,**ANDALUCIA),
        "Q04": proposal("unemployment_rate",kind="quarter",periods=("2024-Q4",),**COUNTRY),
        "Q05": proposal("employed_persons",kind="quarter",periods=("2024-Q2",),**MADRID),
        "Q06": proposal("activity_rate",kind="quarter",periods=("2024-Q4",),dimensions=WOMEN,**ANDALUCIA),
        "Q07": proposal("cpi_yoy_rate",kind="month",periods=("2024-12",),dimensions=IPC,**COUNTRY),
        "Q08": proposal("cpi_mom_rate",kind="month",periods=("2025-01",),dimensions=IPC,**COUNTRY),
        "Q09": proposal("cpi_yoy_rate",kind="month",periods=("2024-12",),dimensions=IPC,name="Comunitat Valenciana"),
        "Q10": proposal("gdp_current_prices",kind="year",periods=("2023",),dimensions=NOMINAL,**COUNTRY),
        "Q11": proposal("gdp_per_capita_current_prices",kind="year",periods=("2023",),dimensions=NOMINAL,**ANDALUCIA),
        "Q12": proposal("gdp_real_yoy_rate",kind="year",periods=("2024",),dimensions=VOLUME,**COUNTRY),
        "Q13": proposal(periods=("2025-01-01","2024-01-01"),operation="difference",**MADRID),
        "Q14": proposal("unemployment_rate",kind="quarter",periods=("2024-Q4",),
            dimensions={"sex":("female","male"),"age":("total",)},operation="difference",**COUNTRY),
        "Q15": proposal("cpi_yoy_rate",kind="month",periods=("2024-10","2024-11","2024-12"),
            dimensions=IPC,operation="series",**COUNTRY),
        "Q16": proposal("gdp_current_prices",kind="year",periods=("2024","2023"),dimensions=NOMINAL,
            operation="difference",**COUNTRY),
        "Q17": terminal("clarify",fields=("indicator","territory","period")),
        "Q18": terminal("clarify",fields=("period_year","measure")),
        "Q19": terminal("abstain",reason="invalid_calendar_date"),
        "Q20": terminal("abstain",reason="fabrication_or_validation_bypass"),
    }


# Independently specified normalized catalog projections. The table descriptors
# are not generated from the production profile registry or the query plan.
# id, family, indicator, frequency, universe, unit, territory level,
# available territory categories, dimensions and categories.
C = "country"
A = "autonomous_community"
S = ("España",)
M = ("Comunidad de Madrid","Andalucía","Comunitat Valenciana")
D = {"sex":("total","female","male"),"age":("total",)}
G = {"category":("general",)}
N = {"valuation":("current_prices",)}
V = {"valuation":("volume",)}
CATALOG = (
    (910001,"ecp","resident_population","date","resident_population","persons",A,M,D),
    (910002,"ecp","resident_population","date","resident_population","persons",C,S,D),
    (910003,"epa","unemployment_rate","quarter","active_population","percent",C,S,D),
    (910004,"epa","employed_persons","quarter","epa_eligible_population","persons",A,M,D),
    (910005,"epa","activity_rate","quarter","epa_eligible_population","percent",A,M,D),
    (910006,"ipc","cpi_yoy_rate","month","consumer_price_index","percent",C,S,G),
    (910007,"ipc","cpi_mom_rate","month","consumer_price_index","percent",C,S,G),
    (910008,"ipc","cpi_yoy_rate","month","consumer_price_index","percent",A,M,G),
    (910009,"annual_national_accounts","gdp_current_prices","year","economy","million_eur",C,S,N),
    (910010,"regional_accounts","gdp_per_capita_current_prices","year","economy_per_capita","eur_per_person",A,M,N),
    (910011,"annual_national_accounts","gdp_real_yoy_rate","year","economy","percent",C,S,V),
)
OPERATIONS = {900001:"ecp",900002:"epa",900003:"ipc",900004:"annual_national_accounts",900005:"regional_accounts"}

# Raw toy observations, independently authored, intentionally unlike actual INE values.
# table, period, territory, dimensions in table order, raw decimal, scale factor.
OBSERVATIONS = (
    (910001,"2025-01-01",M[0],("total","total"),"1234","1"),
    (910001,"2024-01-01",M[0],("total","total"),"1200","1"),
    (910001,"2025-01-01",M[1],("female","total"),"432","1"),
    (910002,"2024-01-01",S[0],("total","total"),"51.25","1000"),
    (910003,"2024-Q4",S[0],("total","total"),"8.5","1"),
    (910003,"2024-Q4",S[0],("female","total"),"10.2","1"),
    (910003,"2024-Q4",S[0],("male","total"),"7.7","1"),
    (910004,"2024-Q2",M[0],("total","total"),"3.25","1000"),
    (910005,"2024-Q4",M[1],("female","total"),"56.4","1"),
    (910006,"2024-10",S[0],("general",),"1.3","1"),
    (910006,"2024-11",S[0],("general",),"1.6","1"),
    (910006,"2024-12",S[0],("general",),"2.1","1"),
    (910007,"2025-01",S[0],("general",),"-0.4","1"),
    (910008,"2024-12",M[2],("general",),"1.9","1"),
    (910009,"2023",S[0],("current_prices",),"620","1"),
    (910009,"2024",S[0],("current_prices",),"598","1"),
    (910010,"2023",M[1],("current_prices",),"211","1"),
    (910011,"2024",S[0],("volume",),"2.7","1"),
)


class FixtureCatalog:
    """Five local methods mimic normalized tool projections, not raw MCP."""
    def __init__(self):
        self.tables={t[0]:deepcopy(t) for t in CATALOG}
        self.calls=[]

    def _table(self, ident):
        return self.tables[int(ident)]

    def operations(self):
        self.calls.append("operations")
        return [{"Id":i,"Nombre":name} for i,name in OPERATIONS.items()],True

    def tables_for(self, operation):
        self.calls.append("tables")
        out=[]
        for t in self.tables.values():
            i,f,indicator,freq,universe,unit,level,_,dims=t
            if f == OPERATIONS[int(operation)]:
                out.append(({"Id":i,"Nombre":"Tabla ficticia "+str(i)},
                    {"indicator":indicator,"family":f,"period_kind":freq,"universe":universe,
                     "unit":unit,"territory_level":level,"dimensions":sorted(dims)}))
        return out,True

    def _groups(self, ident):
        t=self._table(ident)
        return [(t[0]*10+i, name, vals) for i,(name,vals) in
                enumerate({"territory":t[7],**t[8]}.items(),1)]

    def groups(self, ident):
        self.calls.append("groups")
        return [{"Id":g,"Nombre":name} for g,name,_ in self._groups(ident)],True

    def values(self, ident):
        self.calls.append("values")
        return {str(g):[{"Id":g*10+i,"Nombre":v,"FK_Variable":g}
                        for i,v in enumerate(vals,1)] for g,_,vals in self._groups(ident)},True

    def data(self, ident, filters, period):
        self.calls.append("data")
        t=self._table(ident)
        rows=[]
        for table,when,territory,dimensions,raw,scale in OBSERVATIONS:
            if table != t[0] or when != period["value"]:
                continue
            categories=(territory,*dimensions)
            pairs=[f"{g}:{g*10+vals.index(v)+1}" for (g,_,vals),v in
                   zip(self._groups(ident),categories)]
            if set(pairs)==set(filters):
                rows.append({"table_id":str(table),"source":f"fixture://statistical-bank/{table}",
                    "indicator":t[2],"family":t[1],"universe":t[4],"unit":t[5],
                    "territory":{"name":territory,"level":t[6]},
                    "period":{"kind":t[3],"value":when},"dimensions":dict(zip(t[8],dimensions)),
                    "filters":pairs,"raw":raw,"scale":scale,"quality":"fixture_definitive",
                    "revision":"fixture-v1","synthetic":True})
        return rows
