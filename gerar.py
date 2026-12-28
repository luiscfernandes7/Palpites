import json, os, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone

CHAVE = os.environ["API_KEY"]
BASE = "https://api.the-odds-api.com/v4/sports"
PRIORIDADE = ["soccer_portugal_primeira_liga", "soccer_epl", "soccer_spain_la_liga",
              "soccer_italy_serie_a", "soccer_uefa_champs_league",
              "soccer_france_ligue_one", "soccer_germany_bundesliga"]
CASAS = "betclic_fr,bwin_de,pinnacle,betsson,nordicbet,onexbet,sport888,coolbet"
REFERENCIA = {"betclic_fr": "Betclic FR", "bwin_de": "Bwin DE"}
MAX_PEDIDOS = 8  # ligas por dia, para caber nos 500 créditos mensais
agora = datetime.now(timezone.utc).replace(microsecond=0)
iso = lambda d: d.strftime("%Y-%m-%dT%H:%M:%SZ")

def analisar(jogo, desporto):
    grupos = {}
    for casa in jogo["bookmakers"]:
        if "_ex_" in casa["key"] or casa["key"] == "matchbook":
            continue  # bolsas cobram comissão
        for m in casa["markets"]:
            if m["key"] not in ("h2h", "totals"):
                continue
            linha = (m["key"], m["outcomes"][0].get("point"))
            precos = {o["name"]: o["price"] for o in m["outcomes"]}
            grupos.setdefault(linha, []).append((casa["key"], precos))
    dicas = []
    for (mercado, ponto), casas in grupos.items():
        if len(casas) < 4:
            continue
        for nome in casas[0][1]:
            # probabilidade média do mercado, sem a margem das casas
            probs = [(1 / p[nome]) / sum(1 / x for x in p.values()) for _, p in casas if nome in p]
            prob = sum(probs) / len(probs)
            refs = {REFERENCIA[c]: p[nome] for c, p in casas if c in REFERENCIA and nome in p}
            if not refs:
                continue
            odd = max(refs.values())
            casa = ", ".join(f"{c} {o:.2f}" for c, o in refs.items())
            valor = prob * odd - 1
            if not (prob >= 0.70 and odd >= 1.20):
                continue
            if mercado == "totals":
                texto = f'{"Mais" if nome == "Over" else "Menos"} de {ponto} {"pontos" if desporto == "NBA" else "golos"}'
            else:
                texto = "Empate" if nome == "Draw" else f"Vitória: {nome}"
            dicas.append({"desporto": desporto, "jogo": f'{jogo["home_team"]} - {jogo["away_team"]}',
                          "hora": jogo["commence_time"], "dica": texto, "odd": odd, "casa": casa,
                          "prob": round(prob * 100, 1), "valor": round(valor * 100, 1)})
    return dicas

def pedir(caminho, **params):
    params["apiKey"] = CHAVE
    with urllib.request.urlopen(f"{BASE}{caminho}?{urllib.parse.urlencode(params)}", timeout=30) as r:
        return json.load(r)

def main():
    janela = {"commenceTimeFrom": iso(agora), "commenceTimeTo": iso(agora + timedelta(hours=24))}
    futebol = [s["key"] for s in pedir("/") if s["key"].startswith("soccer_") and not s["has_outrights"]]
    futebol.sort(key=lambda k: PRIORIDADE.index(k) if k in PRIORIDADE else len(PRIORIDADE))
    dicas, pedidos = [], 0
    for liga in ["basketball_nba"] + futebol:
        if pedidos == MAX_PEDIDOS:
            break
        try:
            if not pedir(f"/{liga}/events", **janela):  # não gasta créditos
                continue
            pedidos += 1
            desporto = "NBA" if liga == "basketball_nba" else "Futebol"
            for jogo in pedir(f"/{liga}/odds", bookmakers=CASAS, markets="h2h,totals", **janela):
                dicas += analisar(jogo, desporto)
        except urllib.error.HTTPError as e:
            print(liga, e.code)
            if e.code in (401, 429):
                raise
    dicas.sort(key=lambda d: -d["prob"])
    with open("dados.json", "w", encoding="utf-8") as f:
        json.dump({"atualizado": iso(agora), "dicas": dicas[:8]}, f, ensure_ascii=False, indent=1)

if __name__ == "__main__":
    main()
