import json, os, urllib.request
from datetime import datetime, timedelta, timezone

CHAVE = os.environ["API_KEY"]
LIGAS = {"soccer_portugal_primeira_liga": "Futebol", "soccer_epl": "Futebol",
         "soccer_spain_la_liga": "Futebol", "soccer_italy_serie_a": "Futebol",
         "soccer_uefa_champs_league": "Futebol", "basketball_nba": "NBA"}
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
            grupos.setdefault(linha, []).append((casa["title"], precos))
    dicas = []
    for (mercado, ponto), casas in grupos.items():
        if len(casas) < 4:
            continue
        for nome in casas[0][1]:
            # probabilidade média do mercado, sem a margem das casas
            probs = [(1 / p[nome]) / sum(1 / x for x in p.values()) for _, p in casas if nome in p]
            prob = sum(probs) / len(probs)
            casa, odd = max(((c, p[nome]) for c, p in casas if nome in p), key=lambda x: x[1])
            valor = prob * odd - 1
            if not (0.02 <= valor <= 0.15 and odd <= 3.5):
                continue
            if mercado == "totals":
                texto = f'{"Mais" if nome == "Over" else "Menos"} de {ponto} {"pontos" if desporto == "NBA" else "golos"}'
            else:
                texto = "Empate" if nome == "Draw" else f"Vitória: {nome}"
            dicas.append({"desporto": desporto, "jogo": f'{jogo["home_team"]} - {jogo["away_team"]}',
                          "hora": jogo["commence_time"], "dica": texto, "odd": odd, "casa": casa,
                          "prob": round(prob * 100, 1), "valor": round(valor * 100, 1)})
    return dicas

def main():
    dicas = []
    for liga, desporto in LIGAS.items():
        url = (f"https://api.the-odds-api.com/v4/sports/{liga}/odds?apiKey={CHAVE}&regions=eu"
               f"&markets=h2h,totals&commenceTimeFrom={iso(agora)}&commenceTimeTo={iso(agora + timedelta(hours=24))}")
        with urllib.request.urlopen(url, timeout=30) as r:
            for jogo in json.load(r):
                dicas += analisar(jogo, desporto)
    dicas.sort(key=lambda d: -d["valor"])
    with open("dados.json", "w", encoding="utf-8") as f:
        json.dump({"atualizado": iso(agora), "dicas": dicas[:8]}, f, ensure_ascii=False, indent=1)

if __name__ == "__main__":
    main()
