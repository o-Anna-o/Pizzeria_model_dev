from threading import RLock, Thread
from math import prod

import plotly.graph_objects as go
from dash import Dash, Input, Output, State, ctx, dash_table, dcc, html, no_update
import config as c
from controller import Controller, duration
from experiment import Experiment
from journal import failure, logger

app = Dash(__name__,title="Модель Пиццерии",update_title=None)
ctrl = Controller(c.Config())
exp = Experiment()
lock = RLock()
actions = {
    "Старт": "Запустить моделирование с выбранными параметрами",
    "Пауза": "Приостановить модельные часы",
    "Продолжение": "Продолжить текущий прогон",
    "Перезапуск": "Начать смену заново с выбранными параметрами",
    "Сброс": "Очистить результаты моделирования и вернуться к настройке",
}
columns = (*c.NAMES,"Самовывоз в нормативе, %","Доставка в нормативе, %",
           "Удовлетворённость, %","Затраты, руб./ч")
graph_config = {"displayModeBar":False,"responsive":True}


def field(label,component):
    return html.Label([html.Span(label),component])


def number(id,value,maximum):
    return dcc.Input(id=id,type="number",min=1,max=maximum,step=1,value=value)


def demand(id):
    return field("Спрос, заказ/ч",dcc.Dropdown(c.DEMAND,45,id=id,clearable=False,searchable=False))


def panel(*children):
    return html.Section(children,className="panel")


def stats(pairs):
    return [html.Div([html.Small(k),html.Strong(str(v))],className="stat") for k,v in pairs]


def figure(m):
    fig = go.Figure()
    points = [(0,3),(1,3),(0,2),(1,2),(2,2),(1,1),(0,0),(1,0),(2,0)]
    labels = ["Заказы","Разделение","Повара","Печные модули","Упаковщики",
              "Сборка заказа","Самовывоз","Курьеры","Клиент"]
    details = [f"Поступило {len(m.orders)}",f"Пицц {len(m.pizzas)}"]
    for p in m.pools[:3]:
        details.append(f"Занято {len(p.busy)} / {p.resource.capacity} · очередь {len(p.waiting)}")
    details += [f"Собрано {sum(o.ready is not None for o in m.orders)}",
                f"Выдано {sum(o.end is not None and not o.delivery for o in m.orders)}",
                f"Занято {len(m.pools[3].busy)} / {m.cfg.couriers} · очередь {len(m.pools[3].waiting)}",
                f"Доставлено {sum(o.end is not None and o.delivery for o in m.orders)}"]
    for path,dashed in [([points[0],points[1],(1,2.55),(0,2.55),points[2],points[3],points[4],(2,1),points[5]],False),
                        ([points[5],(0,1),points[6]],False),([points[5],points[7],points[8]],False),
                        ([points[6],(-.48,0),(-.48,2.43),(2,2.43),points[4]],True),
                        ([points[8],(2,-.33),(1,-.33),points[7]],True)]:
        x,y = zip(*path)
        fig.add_scatter(x=x,y=y,mode="lines",line=dict(color="#e3aa60" if dashed else "#748a9e",dash="dot" if dashed else "solid"),hoverinfo="skip")
        for a,b in zip(path,path[1:]):
            if b in points:
                x0,y0=b
                fig.add_annotation(x=x0+(a[0]-x0)*.47,y=y0+(a[1]-y0)*.47,ax=(a[0]-x0)*15,ay=(y0-a[1])*15,text="",arrowhead=3,arrowcolor="#e0b07c")
    for i,((x,y),label,detail) in enumerate(zip(points,labels,details)):
        fig.add_shape(type="rect",x0=x-.42,x1=x+.42,y0=y-.2,y1=y+.22,
                      fillcolor="#21303c",line=dict(color="#976d44"))
        fig.add_annotation(x=x,y=y+.02,text=f"<b>{label}</b><br>{detail}",showarrow=False,font=dict(size=12,color="#ffdaa6"))
    for idx,node in enumerate((2,3,4,7)):
        pool=m.pools[idx]
        x,y=points[node]
        for ch in range(1,pool.resource.capacity+1):
            # For ovens each column represents one four-slot module.
            col,row = (ch-1)%10,(ch-1)//10
            px,py=x-.36+col*.079,y-.28-row*.091
            if idx==1:
                module,slot=divmod(ch-1,c.SLOTS)
                px=x-.38+module*.082+(slot%2)*.027
                py=y-.28-(slot//2)*.081
                if slot==0:
                    fig.add_shape(type="rect",x0=px-.015,x1=px+.043,y0=py-.12,y1=py+.04,
                                  line=dict(width=1,color="#976d44"))
            key=pool.busy.get(ch)
            fig.add_scatter(x=[px],y=[py],mode="markers+text" if key and idx!=1 else "markers",
                texttemplate=str(key[1] or key[0]) if key and idx!=1 else None,
                textfont=dict(size=8,color="#151b20"),
                marker=dict(size=12 if idx!=1 else 5,symbol="square",color="#ffb663" if key else "#475967"),
                customdata=[key[0] if key else 0],text=[f"{c.NAMES[idx]} №{ch} · "+(f"заказ №{key[0]}, "+(f"пицца №{key[1]} · {m.pizzas[key[1]-1].state}" if key[1] else m.orders[key[0]-1].state) if key else "свободно")],
                hovertemplate="%{text}<extra></extra>")
        for j,(oid,pid) in enumerate(list(pool.waiting)[:6]):
            fig.add_scatter(x=[x-.33+.13*j],y=[y+.33],mode="markers+text",
                text=[str(pid or oid)],textposition="middle center",textfont=dict(size=9,color="#10171e"),
                marker=dict(size=16,color="#e1ae76" if pid else "#84cabb"),
                customdata=[oid],hovertemplate=("Пицца" if pid else "Самовывоз" if idx==2 else "Заказ")+" №%{text}<extra></extra>")
    for channel,(oid,_) in m.pools[3].busy.items():
        o=m.orders[oid-1]
        returning=o.end is not None
        fraction=(1-(m.now-o.end)/o.trip) if returning else min(1,(m.now-o.start)/o.trip)
        fig.add_scatter(x=[1+fraction],y=[-.33 if returning else .13+(channel%3)*.06],mode="markers+text",
            text=[str(channel if returning else oid)],marker=dict(size=15,color="#8bc6b6"),
            textfont=dict(size=9,color="#111"),customdata=[oid],
            hovertemplate=f"Курьер №{channel} · {o.state} · заказ №{oid}<extra></extra>")
    fig.update_xaxes(range=[-.55,2.5],visible=False,fixedrange=True)
    fig.update_yaxes(range=[-.55,3.35],visible=False,fixedrange=True)
    fig.update_layout(showlegend=False,margin=dict(l=4,r=4,t=8,b=5),paper_bgcolor="#17212c",plot_bgcolor="#17212c",
                      height=415,uirevision="scheme")
    return fig


visual = html.Div([
    html.Aside(panel(html.H3("Параметры модели"),demand("demand"),
        *[field(n,number(f"v{i}",v,m)) for i,(n,v,m) in enumerate(zip(c.NAMES,c.Config().resources,c.LIMITS))],
        field("Ускорение",dcc.Dropdown([{"label":f"×{s}","value":s} for s in c.SPEEDS],100,id="speed",clearable=False,searchable=False)),
        html.Div([html.Button(a,id=a,title=tip) for a,tip in actions.items()],className="buttons"))),
    html.Main([panel(html.H3("Схема обслуживания"),html.Div(id="status"),dcc.Graph(id="scheme",config=graph_config)),
               html.Div(id="hud",className="stats")]),
    html.Aside(panel(html.H3("Карточка заказа"),field("Номер заказа",dcc.Input(id="order",type="number",min=1,step=1,value=1)),html.Div(id="card")),className="order-pane"),
    html.Section([html.H3("Журнал событий"),html.Div(id="events")],className="panel event-pane")
],id="workspace",className="workspace")
experiment = html.Div([
    panel(html.H3("Параметры эксперимента"),demand("ed"),html.Div(["Ресурс","От","До"],className="range"),
          *[html.Div([n,number(f"lo{i}",1,m),number(f"hi{i}",m,m)],className="range") for i,(n,m) in enumerate(zip(c.NAMES,c.LIMITS))],
          html.Button("Запустить эксперимент",id="launch",title="Найти пять самых дешёвых допустимых вариантов"),html.Button("Остановить эксперимент",id="cancel",title="Остановить поиск и сохранить рассчитанные варианты")),
    html.Div([panel(html.H3("Ход эксперимента"),html.Div(id="progress")),
        panel(html.H3("Сводные результаты эксперимента"),dash_table.DataTable(id="results",
        columns=[{"name":col,"id":col,"type":"numeric"} for col in columns],sort_action="none",
        page_action="none",
        style_table={"overflowX":"auto","overflowY":"auto","maxHeight":"650px"},style_cell={"backgroundColor":"#17212c","color":"#e6e9ed","whiteSpace":"normal",
        "height":"auto","fontFamily":"inherit","border":"1px solid #33404b","padding":"7px"},
        style_header={"backgroundColor":"#263544","fontWeight":"bold"}),html.Div(id="detail"))])],className="experiment")
app.layout = html.Div([dcc.Interval(id="tick",interval=500),html.Header([html.H1("Модель Пиццерии"),html.Div(id="header-state"),html.Div([html.Small("Модельное время"),html.Strong(id="clock")])]),
    dcc.RadioItems([{"label":name,"value":name,"title":tip} for name,tip in (
        ("Моделирование","Открыть схему обслуживания"),("Эксперимент","Открыть подбор ресурсов"),
        ("Журнал событий","Посмотреть события текущей смены"))],"Моделирование",inline=True,id="tab",className="tabs"),
    html.Nav([html.A("Параметры",href="#demand",title="Перейти к настройкам модели"),html.A("Аналитика",href="#analytics",title="Перейти к показателям смены")],className="links",id="nav"),
    html.Div(visual,id="visual"),html.Div(experiment,id="experimental",style={"display":"none"})])


@app.callback(Output("visual","style"),Output("experimental","style"),Output("nav","style"),Output("workspace","className"),Input("tab","value"))
def tab(name):
    hidden={"display":"none"}
    if name=="Эксперимент":
        return hidden,{},hidden,"workspace"
    if name=="Журнал событий":
        return {},hidden,hidden,"workspace journal-view"
    return {},hidden,{},"workspace"


@app.callback(Output("order","value"),Input("scheme","clickData"),prevent_initial_call=True)
def pick(data):
    if not data or not data.get("points"):
        return no_update
    return data["points"][0].get("customdata") or no_update


@app.callback(Output("header-state","children"),Input("status","children"),Input("speed","value"))
def header_state(status,speed):
    return f"{status or 'Готово к запуску'} · ×{speed}"


@app.callback(*[Output(k,"disabled") for k in ("demand","v0","v1","v2","v3")],Input("status","children"))
def lock_parameters(_):
    return [ctrl.status!="Готово к запуску"]*5


@app.callback(*[Output(k,"children") for k in ("clock","status","hud","card","events")],Output("scheme","figure"),
    Input("tick","n_intervals"),Input("speed","value"),Input("order","value"),*[Input(a,"n_clicks") for a in actions],
    State("demand","value"),*[State(f"v{i}","value") for i in range(4)])
def render(_,speed,oid,*values):
    global ctrl
    with lock:
        action=ctx.triggered_id
        message=""
        try:
            if action in ("Сброс","Перезапуск") or (action in ("Старт","Шаг +1 минута","Продолжение") and ctrl.status=="Готово к запуску"):
                ctrl=Controller(c.Config(*values[-5:]),debug=True)
                if action=="Перезапуск":
                    action="Старт"
            ctrl.update(action,speed)
        except ValueError as err:
            message=str(err)
        except Exception:
            failure(ctrl.model,1)
            ctrl.status="Ошибка. Подробности в logs/errors.log"
        m=ctrl.model
        completed=[o for o in m.orders if o.end is not None]
        pairs=[("Поступило",len(m.orders)),("Завершено",len(completed)),("В системе",len(m.orders)-len(completed))]
        for i,k in enumerate(("Самовывоз в нормативе","Доставка в нормативе")):
            group=[o for o in completed if o.delivery==bool(i) and o.arrival>=c.WARMUP]
            pairs.append((k,f"{100*sum(o.end-o.arrival<=c.DEADLINES[i] for o in group)/len(group):.1f} %" if group else "—"))
        observed=[o for o in completed if o.arrival>=c.WARMUP]
        ontime=sum(o.end-o.arrival<=c.DEADLINES[int(o.delivery)] for o in observed)
        pairs.extend([("Удовлетворённость",f"{100*ontime/len(observed):.1f} %" if observed else "—"),
            ("Среднее время",duration(sum(o.end-o.arrival for o in observed)/len(observed)) if observed else "—"),
            ("Затраты, руб./ч",m.cfg.cost)])
        analytics=[("В нормативе",ontime),("Просрочено",len(observed)-ontime)]
        span=max(0,min(m.now,c.HORIZON)-c.WARMUP)
        for n,p in zip(c.NAMES,m.pools):
            p.measure(m.now)
            analytics.append((n+" · загрузка",f"{100*p.area/(p.resource.capacity*span):.2f} %" if span else "—"))
        analytics.append(("Средняя очередь Н2",round(m.pools[1].queue_area/span,3) if span else "—"))
        for i,k in enumerate(("Среднее время самовывоза","Среднее время доставки")):
            group=[o for o in observed if int(o.delivery)==i]
            analytics.append((k,duration(sum(o.end-o.arrival for o in group)/len(group)) if group else "—"))
        if ctrl.status=="Выполняется":
            message=("Разогрев" if m.now<c.WARMUP else "Приём завершён · обработка оставшихся заказов" if m.now>=c.HORIZON else ctrl.status)
        card="Заказ ещё не поступил"
        if type(oid) is int and 1<=oid<=len(m.orders):
            o=m.orders[oid-1]
            card=[html.H4(f"№ {o.id} · "+("Доставка" if o.delivery else "Самовывоз")),
                html.P(f"{o.state} · упаковано {o.packed} из {len(o.pizzas)}"),
                html.P("Поступил "+duration(o.arrival)),
                html.P("Готов "+(duration(o.ready) if o.ready is not None else "—")),
                html.P("Передан "+(duration(o.end) if o.end is not None else "—")),
                html.P(f"Норматив {c.DEADLINES[int(o.delivery)]} мин · "+("в работе" if o.end is None else "соблюдён" if o.end-o.arrival<=c.DEADLINES[int(o.delivery)] else "превышен")),
                html.P("Время выполнения "+duration((o.end if o.end is not None else m.now)-o.arrival)),
                *[html.P(f"Пицца №{i} · {m.pizzas[i-1].size} · {m.pizzas[i-1].state}") for i in o.pizzas]]
        events=[html.P(f"{duration(t)} · №{o}"+(f" / пицца №{p}" if p else "")+f" · {s}") for t,o,p,s in reversed(m.events)]
        listing=[html.Li(f"№{o.id} · "+("Доставка" if o.delivery else "Самовывоз")+
                    f" · {o.packed}/{len(o.pizzas)} · {o.state} · {duration((m.now if o.end is None else o.end)-o.arrival)}")
                 for o in reversed(m.orders)]
        card=html.Div([card if isinstance(card,str) else html.Div(card),html.Details([html.Summary("Список заказов"),html.Ol(listing,className="journal")])])
        charts=[]
        if ctrl.status=="Завершено" and observed:
            for title,labels,values,unit in (
                ("Средняя загрузка ресурсов",c.NAMES,
                 [100*p.area/(p.resource.capacity*span) for p in m.pools],"%"),
                ("Время выполнения заказов",["Самовывоз","Доставка"],
                 [sum(times)/len(times) if times else None for times in
                  ([o.end-o.arrival for o in observed if int(o.delivery)==i] for i in range(2))],"мин"),
            ):
                chart=go.Figure(go.Bar(x=labels,y=values,marker_color="#e6ab69"))
                chart.update_layout(title=title,yaxis_title=unit,template="plotly_dark",
                                    paper_bgcolor="#17212c",plot_bgcolor="#17212c",height=290)
                charts.append(dcc.Graph(figure=chart,config=graph_config))
        hud=stats(pairs)+[html.Details([html.Summary("Аналитика",title="Открыть показатели и графики смены"),html.Div(stats(analytics),className="stats"),*charts],id="analytics")]
        return duration(m.now),message or ctrl.status,hud,card,events,figure(m)


@app.callback(Output("progress","children"),Output("results","data"),Output("results","style_data_conditional"),
    Input("tick","n_intervals"),Input("launch","n_clicks"),Input("cancel","n_clicks"),Input("ed","value"),
    *[Input(f"{side}{i}","value") for i in range(4) for side in ("lo","hi")])
def progress(_,launch,cancel,demand,*bounds):
    global exp
    with lock:
        try:
            ranges=[]
            for lo,hi,maximum in zip(bounds[::2],bounds[1::2],c.LIMITS):
                if type(lo) is not int or type(hi) is not int or not 1<=lo<=hi<=maximum:
                    raise ValueError(f"Допустимый диапазон от 1 до {maximum}")
                ranges.append(range(lo,hi+1))
        except ValueError as err:
            if ctx.triggered_id=="cancel":
                exp.stop.set()
            return str(err),no_update,no_update
        if ctx.triggered_id=="launch" and exp.status!="Выполняется":
            exp=Experiment()
            exp.status="Выполняется"
            exp.total=prod(map(len,ranges))
            Thread(target=exp.run,args=(demand,ranges),daemon=True).start()
        if ctx.triggered_id=="cancel":
            exp.stop.set()
        rows=list(exp.rows)
        total=exp.total or prod(map(len,ranges))
        pairs=[("Статус",exp.status),("Модельное время прогона",duration(exp.time)),("Время расчёта",duration(exp.elapsed)),
            ("Проверено конфигураций",f"{len(rows)} / {total}"),("Прогресс",f"{100*len(rows)/total:.2f} %"),
            ("Выполнено прогонов",exp.runs),("Текущее повторение",exp.rep),("Допустимых конфигураций",sum(r["valid"] for r in rows))]
        if exp.cfg:
            pairs.extend(zip(c.NAMES,exp.cfg.resources))
        if exp.best and exp.ended and not exp.stop.is_set():
            pairs.append(("Оптимальная конфигурация"," / ".join(map(str,exp.best["cfg"].resources))))
        records=[]; styles=[]
        for rank,r in enumerate(exp.leaders):
            cfg=r["cfg"]
            values=[*cfg.resources, *[round(v,3) for v in r["pct"]], round(r["satisfaction"],3), cfg.cost]
            records.append(dict(zip(columns,values),id=r["id"]))
            styles.append({"if":{"row_index":rank},"color":"#8cddbf","fontWeight":"bold" if rank==0 else "normal"})
        return [html.Div(stats(pairs),className="stats"),html.Progress(value=len(rows),max=total)],records,styles


@app.callback(Output("detail","children"),Input("results","active_cell"),Input("results","data"))
def detail(cell,data):
    if not cell or cell.get("row_id") not in {row["id"] for row in (data or [])}:
        return ""
    r=exp.rows[cell["row_id"]]
    return html.Div(stats([("Среднее время самовывоза",duration(r["mean"][0])),("Среднее время доставки",duration(r["mean"][1])),
        ("Среднее время заказа",duration(r["total_mean"])),*[(n+" · загрузка",f"{v:.2f} %") for n,v in zip(c.NAMES,r["loads"])],
        ("Средняя очередь Н2",round(r["queue"],3)),("Учтено самовывоз / доставка"," / ".join(map(str,r["counts"]))),
        ("Повторения",r["repeats"]),("Погрешность 95%, п.п."," / ".join(f"±{v:.2f}" for v in r["error"])),
        ("Пограничный результат","Да" if r["border"] else "Нет")]),className="stats")

