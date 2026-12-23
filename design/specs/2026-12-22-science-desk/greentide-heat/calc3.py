exec(open(__import__("os").path.join(__import__("os").path.dirname(__file__) or ".","calc.py")).read().split('print("check')[0])
P=((0,0),(25,25),(50,40),(100,60),(200,80),(400,100),(4000,1000))
def cur(x):
    for (a,b),(c,d) in zip(P,P[1:]):
        if x<=c: return b+(d-b)*(x-a)/(c-a)
def h(air,safe=36,t=0.62):
    if air<=safe: return '-'
    return round(t/max(cur(air-safe)*6.45e-5,0.000375)*60/2500,1)
print("tile | crowns(air=tile) down/dead | no-sun open(air=tile+12) down/dead | real Tw at RH85 (tile air)")
for name,T in (('min',35.5),('p10',38.9),('median',45.5),('p90',57.5),('max',64.4),('run test',34),('staging',18)):
    print(name,T,'|',h(T),h(T,t=1),'|',h(T+12),h(T+12,t=1),'|',round(tw(T,85),1))
print("observed check: down at 20-25k ticks = %.1f-%.1f h -> needed air:"%(20000/2500,25000/2500),[a for a in range(40,90) if 8<=h(a)<=10])
