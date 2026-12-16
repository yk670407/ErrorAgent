"""Pure HEDM transitions and deterministic quota allocation."""
from math import isfinite, floor
from fractions import Fraction
import re

SKILLS = ["概念理解", "公式运用", "方法选择", "逻辑推理", "计算能力", "审题能力"]
ETA = 0.2
K = len(SKILLS)


def normalize(xs):
    if not xs or any(type(x) not in (int, float) or not isfinite(x) or x < 0 for x in xs):
        raise ValueError("向量含非法值")
    total = sum(xs)
    if not isfinite(total) or total <= 0:
        raise ValueError("权重之和必须为正")
    return [x / total for x in xs]


def aggregate(rows, weights):
    if len(rows) != len(weights) or any(len(r) != len(rows[0]) for r in rows):
        raise ValueError("错因向量和模型权重不匹配")
    w = normalize(weights)
    return [sum(a*b for a,b in zip(w,col)) for col in zip(*map(normalize,rows))]


def update(scores, p=None, target=None, eta=ETA):
    if not 0 < eta < 1 or any(not 0 <= x <= 100 for x in scores):
        raise ValueError("参数超出范围")
    if p is not None:
        if len(p) != len(scores) or target is not None:
            raise ValueError("更新条件无效")
        return [s*(1-eta*x) for s,x in zip(scores,normalize(p))]
    return [(100+s)/2 if i == target else s for i,s in enumerate(scores)]


def recommend(scores, errors, n, alpha):
    if not 0 <= alpha <= 1 or not 1 <= n <= 20:
        raise ValueError("题量或权重超出范围")
    debt = [100-x for x in scores]
    long = normalize(debt) if sum(debt) else []
    recent = aggregate(errors,[1]*len(errors)) if errors else []
    q = ([alpha*a+(1-alpha)*b for a,b in zip(long,recent)] if long and recent
         else long or recent or [1/len(scores)]*len(scores))
    counts = [floor(n*x) for x in q]
    rank = sorted(range(len(q)),key=lambda i:round(n*q[i]-counts[i],12),reverse=True)
    for i in rank[:n-sum(counts)]:
        counts[i] += 1
    return dict(long=long,recent=recent,q=q,counts=counts,n=n,alpha=alpha,batch=len(errors))


def equal(a,b):
    def parse(x):
        x = x.strip().replace("−","-").replace(" ","")
        if not re.fullmatch(r"[+-]?(?:\d{1,24}(?:\.\d{1,24})?|\.\d{1,24}|\d{1,24}/\d{1,24})",x):
            raise ValueError("请输入整数、有限小数或分数，例如 3/4")
        try:
            return Fraction(x)
        except ZeroDivisionError:
            raise ValueError("分母不能为零") from None
    return parse(a)==parse(b)


# Each generator varies a parameter monotonically, so a profile never repeats a generated stem.
def exercise(k, serial):
    a = serial+3
    b = 2+serial%7
    items = [
        (f"数轴上，−{a} 与 {b} 两点之间的距离是多少？",a+b,
         f"两点分居原点两侧，距离为 |−{a}−{b}| = {a+b}。"),
        (f"梯形的上底为 {a}，下底为 {a+2}，高为 {b}。求面积。",(a+1)*b,
         f"面积 = (上底 + 下底) × 高 ÷ 2 = ({a} + {a+2}) × {b} ÷ 2 = {(a+1)*b}。"),
        (f"若 x + y = {a}，xy = {b}，求 x² + y²。",a*a-2*b,
         f"用完全平方公式消去未知数，x² + y² = (x+y)² − 2xy = {a}² − 2×{b} = {a*a-2*b}。"),
        (f"整数 x 满足 −{b}x > −{a*b}，求 x 的最大值。",a-1,
         f"两边同除以 −{b} 时不等号反向，得到 x < {a}，因此最大整数是 {a-1}。"),
        (f"计算 {a} × {b+3} − {b}。",a*(b+3)-b,
         f"先算乘法得到 {a*(b+3)}，再减去 {b}，结果为 {a*(b+3)-b}。"),
        (f"仓库有 {a} 箱书，每箱 {b+2} 本。送出 {b} 本后，还剩多少本？",a*(b+2)-b,
         f"送出的是 {b} 本而非整箱。总数 {a} × {b+2} = {a*(b+2)}，剩下 {a*(b+2)-b} 本。")
    ]
    stem,key,solution = items[k]
    return dict(stem=stem,key=str(key),solution=solution,k=k)
