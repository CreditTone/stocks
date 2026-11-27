#!/usr/bin/env python3
"""Export a compact, auditable Atlas US recession input snapshot as JSON."""
import argparse, configparser, json, os
from datetime import date, datetime
from decimal import Decimal

import pymysql

SERIES = (
    "DFEDTARU","DFF","DGS2","DGS10","DGS30","T10Y2Y","T10Y3M","DFII10","WALCL",
    "CPIAUCSL","CPILFESL","PCEPI","PCEPILFE","PPIFIS","T5YIE","T10YIE","T5YIFR",
    "BAMLC0A0CM","BAMLH0A0HYM2","BAMLH0A3HYC","NFCI","ANFCI","STLFSI4","BUSLOANS","TOTBKCR","DRTSCILM","DRTSCIS",
    "ICSA","IC4WSA","CCSA","UNRATE","PAYEMS","JTSJOL","SAHMREALTIME","TEMPHELPS",
    "INDPRO","TCU","RRSFS","PCEC96","HOUST","PERMIT","GDPC1","CFNAI","UMCSENT",
)

def encode(value):
    if isinstance(value, (datetime, date)): return value.isoformat()
    if isinstance(value, Decimal): return float(value)
    raise TypeError(type(value).__name__)

def settings(path):
    parser=configparser.RawConfigParser(); parser.read(os.path.expanduser(path))
    section="client"
    return dict(host=parser.get(section,"host",fallback="150.109.159.37"),
                port=parser.getint(section,"port",fallback=3306),
                user=parser.get(section,"user"), password=parser.get(section,"password"),
                database=parser.get(section,"database",fallback="macro_data"),
                charset="utf8mb4", cursorclass=pymysql.cursors.DictCursor)

def main():
    ap=argparse.ArgumentParser(); ap.add_argument("--cnf",default="~/.my-macro.cnf"); ap.add_argument("--output",required=True)
    args=ap.parse_args(); conn=pymysql.connect(**settings(args.cnf))
    marks=",".join(["%s"]*len(SERIES))
    sql="""WITH latest AS (SELECT series_id,MAX(observation_date) d FROM risk_indicator_observation_current WHERE series_id IN (%s) GROUP BY series_id)
    SELECT l.series_id,l.d latest_date,c.value latest_value,
      (SELECT p.value FROM risk_indicator_observation_current p WHERE p.series_id=l.series_id AND p.observation_date<=DATE_SUB(l.d,INTERVAL 7 DAY) ORDER BY p.observation_date DESC LIMIT 1) value_7d,
      (SELECT p.value FROM risk_indicator_observation_current p WHERE p.series_id=l.series_id AND p.observation_date<=DATE_SUB(l.d,INTERVAL 30 DAY) ORDER BY p.observation_date DESC LIMIT 1) value_30d,
      (SELECT p.value FROM risk_indicator_observation_current p WHERE p.series_id=l.series_id AND p.observation_date<=DATE_SUB(l.d,INTERVAL 90 DAY) ORDER BY p.observation_date DESC LIMIT 1) value_90d,
      (SELECT p.value FROM risk_indicator_observation_current p WHERE p.series_id=l.series_id AND p.observation_date<=DATE_SUB(l.d,INTERVAL 12 MONTH) ORDER BY p.observation_date DESC LIMIT 1) value_12m
    FROM latest l JOIN risk_indicator_observation_current c ON c.series_id=l.series_id AND c.observation_date=l.d ORDER BY l.series_id""" % marks
    with conn.cursor() as cur:
        cur.execute(sql,SERIES); rows=cur.fetchall()
        extras={}
        for table,date_col in (("market_volatility_daily","trade_date"),("us_bankruptcy_statistics","period_end_date"),("shiller_market_valuation","observation_month"),("sec_company_guidance","filing_date")):
            try:
                cur.execute("SELECT COUNT(*) row_count,MIN(`%s`) min_date,MAX(`%s`) max_date FROM `%s`"%(date_col,date_col,table)); extras[table]=cur.fetchone()
            except Exception as exc: extras[table]={"error":str(exc)}
        cur.execute("SELECT series_id,MIN(value) low_52w,MAX(value) high_52w FROM risk_indicator_observation_current WHERE series_id IN ('ICSA','IC4WSA') AND observation_date>=DATE_SUB(CURDATE(),INTERVAL 52 WEEK) GROUP BY series_id")
        claims={r["series_id"]:r for r in cur.fetchall()}
    conn.close()
    payload={"generated_at":datetime.utcnow().isoformat()+"Z","series":{r["series_id"]:r for r in rows},"claims_52w":claims,"table_coverage":extras}
    with open(args.output,"w",encoding="utf-8") as f: json.dump(payload,f,ensure_ascii=False,indent=2,default=encode)
    print(args.output)
if __name__=="__main__": main()
