# OmniSearch

Lokální vyhledávač e-knih, audioknih a videí na [Webshare](https://webshare.cz/), [FastShare](https://fastshare.cz/), [eDisku](https://www.edisk.cz/), [Datoidu](https://datoid.cz/) a [YouTube](https://www.youtube.com/). Výsledky lze filtrovat podle zdroje, jazyka, typu a přípony, řadit podle velikosti a kopírovat do JDownloaderu. Video výsledky zobrazují dostupné obrázkové náhledy a technické údaje.

## Spuštění

Stačí Docker s příkazem `docker compose`. V kořeni staženého repozitáře spusť:

```sh
docker compose up -d --build
```

Otevři [OmniSearch](http://127.0.0.1:8094/). Pokud chceš porovnávat e-knihy se svojí knihovnou Calibre, zkopíruj `.env.example` do `.env` a nastav `CALIBRE_LIBRARY` na absolutní cestu ke složce s `metadata.db`. Aplikace ji čte přes připojení jen pro čtení. Lokální katalog vyhledaných souborů má vlastní Docker svazek.

## API

[Dokumentace HTTP API](static/api.txt) popisuje hledání, návrhy dotazů, metadata videí a kopírování přímých odkazů. Našeptávač se dotazuje FastShare a YouTube podle zvolených zdrojů. Nedávné dotazy se ukládají lokálně v prohlížeči.

## Zdroj obrázku v záhlaví

[John Burston, portolánová mapa Atlantiku (1660), Bodleian Libraries](https://commons.wikimedia.org/wiki/File:Bodleian_Libraries,_Portolan_chart_of_the_Atlantic_Ocean_off_Europe_(upper_half).jpg), volné dílo.

## Licence

[MIT](LICENSE)
