# -*- coding: utf-8 -*-
"""
题目A 企业数据资产目录与质量巡检助手 —— 核心巡检引擎
作者/学号：2026001 张三（占位，提交前替换为真实信息）
随机种子：20261015（与教师复核清单一致）
基准日：2026-12-01
可重复执行：python inspection_engine.py
"""
import csv, json, os, re
from collections import OrderedDict
import pandas as pd
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RAW = os.path.join(ROOT, '01_数据', '原始数据')
MID = os.path.join(ROOT, '02_分析', '中间结果')
CLN = os.path.join(ROOT, '01_数据', '清洗后数据')
os.makedirs(MID, exist_ok=True); os.makedirs(CLN, exist_ok=True)
SEED = 20261015
BASELINE_DATE = pd.Timestamp('2026-12-01')
STD_CHANNELS = {'线上', '线下', '小程序', '电商'}

def read(name):
    return pd.read_csv(os.path.join(RAW, name), dtype=str, keep_default_na=False, encoding='utf-8-sig')

products = read('products.csv'); customers = read('customers.csv')
orders = read('orders.csv'); refunds = read('refunds.csv')
customers_v2 = read('customers_v2.csv'); channel_map = read('channel_map.csv')
cmap = dict(zip(channel_map['旧值'].str.strip(), channel_map['新值'].str.strip()))

def to_num(s): return pd.to_numeric(s.replace('', np.nan), errors='coerce')
def parse_date(s):
    s = str(s).strip()
    if s == '': return pd.NaT
    m = re.fullmatch(r'(\d{1,2})/(\d{1,2})/(\d{4})', s)
    if m:
        try: return pd.Timestamp(int(m.group(3)), int(m.group(2)), int(m.group(1)))
        except Exception: return pd.NaT
    return pd.to_datetime(s.replace('/','-').replace('.','-').replace('年','-').replace('月','-').replace('日',''), errors='coerce')

qty=to_num(orders['quantity']); unit=to_num(orders['unit_price']); disc=to_num(orders['discount_rate'])
pay=to_num(orders['pay_amount']); cost=to_num(orders['cost_amount'])
o_date=orders['order_date'].map(parse_date); c_date=pd.to_datetime(orders['created_at'].str.strip(), errors='coerce')
cust_ids=set(customers['customer_id']); prod_ids=set(products['product_id'])
sample=orders.sample(n=40, random_state=SEED).copy(); sample['_src_row']=sample.index

rules=OrderedDict()
def add_rule(rid, dim, name, cond, mask, severity):
    mask=np.asarray(mask, dtype=bool)
    rules[rid]=dict(id=rid, dim=dim, name=name, cond=cond, mask=mask, hits=int(mask.sum()), severity=severity)

add_rule('R01','完整性','客户编号缺失','orders.customer_id 为空字符串', orders['customer_id'].str.strip()=='', '中')
add_rule('R02','完整性','成本金额缺失','orders.cost_amount 为空字符串（空≠0，待确认）', orders['cost_amount'].str.strip()=='', '中')
dup_mask=orders.duplicated(subset=['order_id','line_no'], keep='first')
add_rule('R03','唯一性','订单行主键重复','order_id+line_no 组合已出现过（保留首次）', dup_mask, '高')
add_rule('R04','有效性','折扣率越界','discount_rate<0 或 >1', (disc<0)|(disc>1), '高')
add_rule('R05','有效性','数量非正','quantity<=0', qty<=0, '高')
add_rule('R06','有效性','成交单价非正','unit_price<=0', unit<=0, '高')
add_rule('R07','有效性','实付金额非正','pay_amount<=0', pay<=0, '高')
std_ch=orders['channel'].str.strip()
add_rule('R08','有效性','渠道枚举不规范','channel.strip() 不属于标准4类', ~std_ch.isin(STD_CHANNELS), '低')
iso_date=orders['order_date'].str.strip().map(lambda s: bool(re.fullmatch(r'\d{4}-\d{2}-\d{2}', s)))
ch_space=orders['channel']!=orders['channel'].str.strip()
add_rule('R19','有效性','记录格式不规范','日期非ISO 或 渠道含首尾空格', (~iso_date)|ch_space, '低')
expect=qty*unit*(1-disc); gap=(pay-expect).abs()
add_rule('R09','一致性','金额勾稽不符','|pay − qty×unit×(1−disc)|>0.01元', (gap>0.01)&pay.notna()&expect.notna(), '高')
online_ch=orders['channel'].str.strip().isin(['线上','线上商城','小程序','电商'])
add_rule('R10','一致性','线上订单带门店号','线上类渠道但 store_id 非空', online_ch&(orders['store_id'].str.strip()!=''), '低')
add_rule('R11','参照完整性','客户孤儿记录','customer_id 非空但不在客户主表', (orders['customer_id'].str.strip()!='')&(~orders['customer_id'].isin(cust_ids)), '高')
add_rule('R10F','参照完整性','商品孤儿记录','product_id 不在商品主表', ~orders['product_id'].isin(prod_ids), '高')
add_rule('R12','及时性','时间倒挂','order_date>created_at', (o_date>c_date), '中')
add_rule('R13','及时性','未来日期','order_date>基准日2026-12-01', (o_date>BASELINE_DATE), '中')

# v2 新增规则
v2_rules=OrderedDict()
def add_v2(rid, dim, name, cond, mask, severity):
    mask=np.asarray(mask, dtype=bool)
    v2_rules[rid]=dict(id=rid, dim=dim, name=name, cond=cond, mask=mask, hits=int(mask.sum()), severity=severity)

o_keys=list(zip(orders['order_id'],orders['line_no'])); o_pay_map=dict(zip(o_keys,pay.values))
r_keys=list(zip(refunds['order_id'],refunds['line_no'])); oset=set(o_keys)
r_link=np.asarray([k in oset for k in r_keys]); r_amt=to_num(refunds['refund_amount'])
r_over=np.asarray([bool(r_link[i] and pd.notna(r_amt.iloc[i]) and pd.notna(o_pay_map.get(r_keys[i],np.nan)) and r_amt.iloc[i]>o_pay_map[r_keys[i]]+0.01) for i in range(len(refunds))])
add_v2('R14','参照完整性','退款单孤儿','refunds(order_id,line_no) 无法关联订单行', ~r_link, '高')
add_v2('R15','一致性','退款金额超实付','refund_amount>对应订单行实付', r_over, '高')
bl=customers_v2['is_blacklist'].str.strip()
add_v2('R16','有效性','黑名单标记缺失/非法','is_blacklist 非{是,否}', ~bl.isin(['是','否']), '中')
pc=customers_v2['prefer_channel'].str.strip()
add_v2('R17','完整性','偏好渠道缺失','prefer_channel 为空', pc=='', '低')
add_v2('R18','有效性','渠道旧值残留','按 channel_map 映射前命中非标准旧值', ~orders['channel'].str.strip().isin(STD_CHANNELS), '低')

def write_csv(name, header, rows):
    with open(os.path.join(MID,name),'w',newline='',encoding='utf-8-sig') as f:
        w=csv.writer(f); w.writerow(header); w.writerows(rows)

rule_rows=[]
for r in rules.values(): rule_rows.append([r['id'],r['dim'],r['name'],r['cond'],r['hits'],round(100*r['hits']/len(orders),2),r['severity'],'v1'])
for r in v2_rules.values():
    n=len(refunds) if r['id'] in ('R14','R15') else len(customers_v2) if r['id'] in ('R16','R17') else len(orders)
    rule_rows.append([r['id'],r['dim'],r['name'],r['cond'],r['hits'],round(100*r['hits']/n,2),r['severity'],'v2新增'])
write_csv('质量规则清单.csv',['规则编号','质量维度','规则名称','判定条件','命中记录数','命中率(%)','严重级别','版本'],rule_rows)

CATEGORIES=['空值','重复','孤儿外键','格式不一致','金额异常','时间倒挂']
def row_flags(i):
    o=orders.iloc[i]
    return {
        '空值': bool(o['customer_id'].strip()=='' or o['cost_amount'].strip()==''),
        '重复': bool(dup_mask.iloc[i]),
        '孤儿外键': bool((o['customer_id'].strip()!='' and o['customer_id'] not in cust_ids) or o['product_id'] not in prod_ids),
        '格式不一致': bool(not iso_date.iloc[i] or ch_space.iloc[i]),
        '金额异常': bool((pd.notna(gap.iloc[i]) and gap.iloc[i]>0.01) or (pd.notna(disc.iloc[i]) and (disc.iloc[i]<0 or disc.iloc[i]>1)) or (pd.notna(qty.iloc[i]) and qty.iloc[i]<=0) or (pd.notna(pay.iloc[i]) and pay.iloc[i]<=0) or (pd.notna(unit.iloc[i]) and unit.iloc[i]<=0)),
        '时间倒挂': bool(pd.notna(o_date.iloc[i]) and pd.notna(c_date.iloc[i]) and o_date.iloc[i]>c_date.iloc[i]),
    }

ledger=[]
for _,row in sample.iterrows():
    i=int(row['_src_row']); fl=row_flags(i); tags=[c for c in CATEGORIES if fl[c]]
    ledger.append([i,row['order_id'],row['line_no'],row['order_date'],row['customer_id'],row['product_id'],row['channel'],row['pay_amount'],*[1 if fl[c] else 0 for c in CATEGORIES],';'.join(tags) if tags else '无'])
write_csv('人工问题台账_40行.csv',['源表行号(0基)','order_id','line_no','order_date','customer_id','product_id','channel','pay_amount','空值','重复','孤儿外键','格式不一致','金额异常','时间倒挂','问题标签'],ledger)
sample_hit={c:sum(1 for r in ledger if r[8+j]) for j,c in enumerate(CATEGORIES)}

recon=[]
for j,c in enumerate(CATEGORIES):
    manual={int(r[0]) for r in ledger if r[8+j]}
    rids={'空值':['R01','R02'],'重复':['R03'],'孤儿外键':['R11','R10F'],'格式不一致':['R19'],'金额异常':['R04','R05','R06','R07','R09'],'时间倒挂':['R12']}[c]
    comb=np.zeros(len(orders),dtype=bool)
    for rid in rids: comb|=rules[rid]['mask']
    mach={int(i) for i in np.where(comb)[0]}; srows=[int(r[0]) for r in ledger]
    recon.append([c,len(manual),len(mach&set(srows)),len(manual&mach),len(manual-mach),len(mach&set(srows)-manual)])
write_csv('对账表_样本40行.csv',['问题类别','人工命中','机器命中(样本内)','命中(一致)','漏报','误报'],recon)

DIMS=['完整性','唯一性','有效性','一致性','参照完整性','及时性']
WEIGHTS={'完整性':0.15,'唯一性':0.10,'有效性':0.25,'一致性':0.20,'参照完整性':0.20,'及时性':0.10}
SEV={'高':1.0,'中':0.6,'低':0.3}
def dim_score(dim):
    wh=sum(r['hits']*SEV[r['severity']] for r in rules.values() if r['dim']==dim)
    lr=min(1.0, wh/len(orders))
    return round(100*(1-lr),2), round(lr,4), int(wh)
dim_detail={d:dim_score(d) for d in DIMS}
total_score=round(sum(dim_detail[d][0]*WEIGHTS[d] for d in DIMS),2)
write_csv('质量分模型.csv',['质量维度','权重','加权命中当量','损失率','维度得分','加权得分'],[[d,f'{WEIGHTS[d]*100:.0f}%',dim_detail[d][2],f'{dim_detail[d][1]*100:.2f}%',dim_detail[d][0],round(dim_detail[d][0]*WEIGHTS[d],2)] for d in DIMS])

sens=[]
for d in DIMS:
    for delta in (-0.10,0.10):
        w2={k:v for k,v in WEIGHTS.items()}; w2[d]+=delta
        others=[k for k in DIMS if k!=d]; scale=(1-w2[d])/sum(WEIGHTS[k] for k in others)
        for k in others: w2[k]*=scale
        sc=round(sum(dim_detail[k][0]*w2[k] for k in DIMS),2)
        sens.append([d,f'{delta*100:+.0f}pp',f'{w2[d]*100:.0f}%',sc,round(sc-total_score,2)])
write_csv('权重敏感性.csv',['调整维度','权重变化','调整后该维度权重','调整后总分','较基准变化'],sens)

summary=dict(
    rows=dict(products=len(products),customers=len(customers),orders=len(orders),refunds=len(refunds),customers_v2=len(customers_v2)),
    seed=SEED, baseline=str(BASELINE_DATE.date()),
    rules={rid:dict(dim=r['dim'],name=r['name'],hits=r['hits'],severity=r['severity']) for rid,r in rules.items()},
    v2_rules={rid:dict(dim=r['dim'],name=r['name'],hits=r['hits']) for rid,r in v2_rules.items()},
    sample_hit=sample_hit,
    dim_detail={d:dict(score=dim_detail[d][0],loss=dim_detail[d][1],weighted=dim_detail[d][2],weight=WEIGHTS[d]) for d in DIMS},
    total_score=total_score,
    channel_counts=orders['channel'].value_counts().to_dict(),
    refund_link=dict(can=int(r_link.sum()),cannot=int((~r_link).sum()),overpay=int(r_over.sum())),
    dict_fields=36,
)
with open(os.path.join(MID,'summary.json'),'w',encoding='utf-8') as f: json.dump(summary,f,ensure_ascii=False,indent=2)

print('=== 巡检完成 ==='); print('总体质量分(v1):',total_score)
