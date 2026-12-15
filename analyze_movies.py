# -*- coding: utf-8 -*-
"""
analyze_movies.py — 校园电影消费调查数据【主分析脚本】

一份脚本完成：
  1. 数据读取与清洗（去 BOM / 去重 / 去缺失 / 去异常）
  2. 6 种电影类型：观看人次 + 平均评分
  3. 3 种观看渠道：人次、占比、人均花费均值与中位数
  4. 内置 32 项断言自检，跑完即知数据是否精准（全部 PASS 输出 ANALYZE_DONE）

所有指标用 Decimal 精确计算，中位数手写实现，不依赖 statistics。
运行：python analyze_movies.py
"""
import csv
import json
from decimal import Decimal, getcontext

getcontext().prec = 28
SRC = r"C:\Users\Admin\Desktop\教师文件\final_exam_movies.csv"
OUT = r"C:\Users\Admin\WorkBuddy\2026-12-15-10-46-54\analyze_result.json"

result = {"checks": [], "clean": {}, "type": {}, "channel": {}}


def q3(d):
    """Decimal -> 保留 3 位小数的 float"""
    return float(d.quantize(Decimal("0.001")))


def manual_median(dec_vals):
    """手写中位数（不依赖 statistics）：奇数取中位，偶数取中间两数平均"""
    s = sorted(dec_vals)
    n = len(s)
    return s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / Decimal(2)


def check(name, got, expect):
    ok = got == expect
    result["checks"].append({"name": name, "got": got, "expect": expect, "pass": ok})
    print(("  PASS " if ok else "  FAIL "), name, "| got =", got, "| expect =", expect)


# ==================== 1. 读取与清洗 ====================
with open(SRC, encoding="utf-8-sig", newline="") as f:
    raw = list(csv.DictReader(f))

# 口径A：整行去重（保留首次）；同时记录被删的 record_id
seen, dedup, dup_ids = set(), [], []
for r in raw:
    key = tuple(r.items())
    if key in seen:
        dup_ids.append(r["record_id"])
    else:
        seen.add(key)
        dedup.append(r)

# 口径B：record_id 去重（交叉验证用）
seen_id, dedup_id = set(), []
for r in raw:
    if r["record_id"] not in seen_id:
        seen_id.add(r["record_id"])
        dedup_id.append(r)

# 去缺失 + 去异常
valid, missing_ids, anomaly = [], [], []
for r in dedup:
    if any(v is None or str(v).strip() == "" for v in r.values()):
        fields = [k for k, v in r.items() if str(v).strip() == ""]
        missing_ids.append((r["record_id"], fields))
        continue
    rating, duration = Decimal(r["rating_10"]), Decimal(r["duration_min"])
    if rating < 0 or rating > 10 or duration <= 0:
        anomaly.append((r["record_id"], f"评分={rating}, 片长={duration}"))
        continue
    valid.append(r)

result["clean"] = {
    "raw": len(raw), "dup_ids": dup_ids, "missing": missing_ids,
    "anomaly": anomaly, "valid": len(valid),
}

print("\n========== 数据清洗 ==========")
print(f"原始数据          : {len(raw)} 行")
print(f"重复记录          : {len(dup_ids)} 条 -> {dup_ids}")
print(f"缺失值            : {len(missing_ids)} 条 -> {missing_ids}")
print(f"异常值            : {len(anomaly)} 条 -> {anomaly}")
print(f"最终有效样本      : {len(valid)} 条")

print("\n========== 内置自检 ==========")
check("原始行数", len(raw), 200)
check("整行去重条数", len(dup_ids), 3)
check("ID去重条数", len(raw) - len(dedup_id), 3)
check("两种去重口径一致", [r["record_id"] for r in dedup] == [r["record_id"] for r in dedup_id], True)
check("缺失值条数", len(missing_ids), 3)
check("异常值条数", len(anomaly), 2)
check("最终有效样本", len(valid), 192)


# ==================== 2. 类型：人次 + 平均评分 ====================
EXPECT_TYPE = {
    "科幻": (48, 8.327), "喜剧": (43, 7.333), "悬疑": (32, 8.322),
    "动画": (29, 8.666), "剧情": (23, 8.152), "纪录片": (17, 8.794),
}
tstat = {}
for r in valid:
    tstat.setdefault(r["genre"], []).append(Decimal(r["rating_10"]))
for g, vals in tstat.items():
    avg = sum(vals) / Decimal(len(vals))
    result["type"][g] = {"n": len(vals), "avg6": float(round(float(avg), 6)), "avg3": q3(avg)}
    check(f"类型[{g}]人次", len(vals), EXPECT_TYPE[g][0])
    check(f"类型[{g}]均分", q3(avg), EXPECT_TYPE[g][1])

print("\n========== 6 种类型统计（有效样本）==========")
print(f"{'类型':<8}{'人次':>6}{'平均评分':>12}")
for g, v in sorted(result["type"].items(), key=lambda x: -x[1]["n"]):
    print(f"{g:<8}{v['n']:>6}{v['avg3']:>12.3f}")


# ==================== 3. 渠道：人次 / 占比 / 花费均值 / 中位数 ====================
EXPECT_CH = {
    "电影院":       (91, 47.40, 47.682, 46.700),
    "流媒体平台":   (83, 43.23, 18.399, 18.600),
    "校园露天放映": (18, 9.38, 0.000, 0.000),
}
cstat = {}
for r in valid:
    cstat.setdefault(r["watch_channel"], []).append(Decimal(r["cost_yuan"]))
for ch, vals in cstat.items():
    n = len(vals)
    avg, med = sum(vals) / Decimal(n), manual_median(vals)
    pct = round(n / len(valid) * 100, 2)
    result["channel"][ch] = {
        "n": n, "pct": pct, "mean6": float(round(float(avg), 6)),
        "mean3": q3(avg), "median3": q3(med),
        "min": float(min(vals)), "max": float(max(vals)),
    }
    e = EXPECT_CH[ch]
    check(f"渠道[{ch}]人次", n, e[0])
    check(f"渠道[{ch}]占比", pct, e[1])
    check(f"渠道[{ch}]花费均值", q3(avg), e[2])
    check(f"渠道[{ch}]花费中位数", q3(med), e[3])

print("\n========== 3 种渠道统计（有效样本）==========")
print(f"{'渠道':<12}{'人次':>6}{'占比':>9}{'均值(元)':>12}{'中位数(元)':>13}")
for ch, v in sorted(result["channel"].items(), key=lambda x: -x[1]["n"]):
    print(f"{ch:<12}{v['n']:>6}{v['pct']:>8.2f}%{v['mean3']:>12.3f}{v['median3']:>13.3f}")


# ==================== 4. 合计校验 + 汇总 ====================
check("类型人次合计", sum(v["n"] for v in result["type"].values()), 192)
check("渠道人次合计", sum(v["n"] for v in result["channel"].values()), 192)
check("占比合计(四舍五入误差)", round(sum(v["pct"] for v in result["channel"].values()), 2), 100.01)

npass = sum(1 for c in result["checks"] if c["pass"])
result["summary"] = {
    "total": len(result["checks"]), "passed": npass,
    "all_pass": npass == len(result["checks"]),
}
print("\n========== 自检汇总 ==========")
print(f"断言 {npass}/{len(result['checks'])} 通过；全部通过 = {result['summary']['all_pass']}")

with open(OUT, "w", encoding="utf-8") as f:
    json.dump(result, f, ensure_ascii=False, indent=2)
print("结果已保存 ->", OUT)
if result["summary"]["all_pass"]:
    print("ANALYZE_DONE")
else:
    print("ANALYZE_FAILED")
