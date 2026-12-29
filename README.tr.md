# ADA Turbo — Ajans İşletim Sistemi & Pixel Office

[![MCP](https://img.shields.io/badge/MCP-Model_Context_Protocol-f59e0b?style=flat-square)](https://modelcontextprotocol.io/)
[![PyPI](https://img.shields.io/pypi/v/ada-turbo-ai-mcp?style=flat-square&color=3775A9)](https://pypi.org/project/ada-turbo-ai-mcp/)
[![Canlı Demo](https://img.shields.io/badge/Canlı_Demo-Pixel_Office-f59e0b?style=flat-square)](https://adacreativeco.github.io/ada-turbo-ai-mcp/)
[![Python](https://img.shields.io/badge/Python-3.10+-3776AB?style=flat-square)](https://python.org)
[![Lisans](https://img.shields.io/badge/Lisans-PolyForm_NC-22c55e?style=flat-square)](LICENSE)
[![Ticari](https://img.shields.io/badge/Ticari-getadaai.com-f97316?style=flat-square)](https://getadaai.com)

[English](README.md) | **Türkçe**

IDE'nizi 26 uzman rollü bir yaratıcı ajansa dönüştürün. **ADA Turbo**, **ADA Creative Co.** ajans işletim sistemini **MCP (Model Context Protocol)** üzerinden sunar; token-dilimlenmiş workflow'lar, deterministik finans/SEO/domain araçları, çoklu ajan pipeline'ları, gömülü MCP App görünümü ve yerel **Pixel Office** arayüzüyle birlikte gelir.

> **Ticari Kullanım:** Bu repo **PolyForm Noncommercial 1.0.0** lisanslıdır. Ticari, müşteri, ajans, startup veya kurumsal kullanım için **[getadaai.com](https://getadaai.com)** adresini kullanabilirsiniz.

---

## Önizleme

**Canlı Demo (kurulum gerektirmez):** [adacreativeco.github.io/ada-turbo-ai-mcp](https://adacreativeco.github.io/ada-turbo-ai-mcp/)

![ADA Turbo Pixel Office](animasyonlar/ada-turbo-walk-preview.gif)

| Pixel Office Arayüzü | Workflow ve Canlı AI Playground |
| :---: | :---: |
| ![Pixel Office Dashboard](docs/assets/dashboard_screenshot.webp) | ![Playground](docs/assets/playground_screenshot.webp) |

---

## Hızlı Başlangıç

### `uvx` ile (önerilen)
```bash
uvx ada-turbo-ai-mcp
```

Sık kullanılan bayraklar:
```bash
uvx ada-turbo-ai-mcp --web --open                               # Sadece web arayüzü + tarayıcı aç
uvx ada-turbo-ai-mcp --no-web                                   # Port açmadan MCP stdio
uvx ada-turbo-ai-mcp doctor                                     # Python, MCP SDK, anahtar & port kontrolü
uvx ada-turbo-ai-mcp --version                                  # Sürüm bilgisini göster
uvx ada-turbo-ai-mcp --transport streamable-http --mcp-port 8001 # Uzak MCP HTTP
```

### Kaynak kod / Docker
```bash
git clone https://github.com/adacreativeco/ada-turbo-ai-mcp.git
cd ada-turbo-ai-mcp
pip install -e .
python server.py
```
```bash
docker build -t ada-turbo .
docker run -p 8001:8001 -v ada_data:/data ada-turbo
```
Tarayıcıda `http://127.0.0.1:8000` adresini açın (`8000` doluysa otomatik boş port seçilir).

---

## IDE Kurulumu (MCP)

Antigravity (`mcp_config.json`), Cursor (`~/.cursor/mcp.json` veya `.cursor/mcp.json`), Windsurf, VS Code (`.vscode/mcp.json`) ya da Claude Desktop (`claude_desktop_config.json`) içine ekleyin:

```json
{
  "mcpServers": {
    "ada-turbo": {
      "command": "uvx",
      "args": ["ada-turbo-ai-mcp"]
    }
  }
}
```

Claude Code CLI:
```bash
claude mcp add ada-turbo -- uvx ada-turbo-ai-mcp
```

---

## Öne Çıkan Özellikler (v2.2.0)

| Alan | İçerik |
| --- | --- |
| **MCP Sunucusu (v1 & v2)** | `mcp>=2.0` (`MCPServer`) ve `mcp 1.x` (`FastMCP`) çift uyumluluk, 11 araç, 5+ kaynak, 13 slash prompt ve `ui://ada-turbo/pixel-office.html` MCP App (`ada_ofis`) |
| **Token Tasarruflu Dilimleme** | `/copy tagline` çağrısı tüm departman yerine sadece Copywriter bölümünü gönderir (`/seo-altyapisi` −%89.4, `/cfo` −%87.6, `/copy` −%76.9) |
| **Yönlendirme & Alias** | Türkçe komutlar, İngilizce alias'lar (`/strategy`, `/brand`, `/creative`, `/seo`, `/crisis`, `/manager`) ve serbest metin niyet yönlendirme |
| **Çoklu Ajan Pipeline'ları** | `ada_pipeline` ve gerçek zincirli `POST /api/pipeline-stream` rolleri sıralı çalıştırır (`lansman`, `kriz`, `buyume`, `yeni-urun`, `icerik-makinesi`), önceki çıktıyı bir sonraki ajana aktarır ve adım + birleşik çıktıları Kanban'a kaydeder |
| **Marka Profili & Özel Ajan** | `.ada-turbo/brand.md` otomatik enjeksiyonu ve `.ada-turbo/agents/*.md` için tarayıcıdan oluştur/düzenle/sil yöneticisi |
| **Deterministik Araçlar** | `ada_cfo_hesapla` (kesin MRR, NRR, GRR, LTV:CAC, P&L, 4 senaryolu Runway — Demo Modunda da çalışır), `ada_seo_denetle` (SSRF korumalı canlı URL denetimi), `ada_marka_domain_kontrol` (ön DNS kontrolü) — hem MCP hem web **Araçlar** modalında |
| **Canlı LLM Streaming** | Gemini, OpenAI, Anthropic Claude, Ollama ve özel OpenAI-uyumlu uç noktalardan `/api/llm-stream`, **Bağlantıyı Test Et** (`/api/llm-test`), `.env` anahtar desteği ve token/maliyet takibi |
| **Çıktılar Kanban Panosu** | Gerçek çıktıları saklama, arama/filtreleme, `Taslak` → `QC İnceleme` → `Onaylandı` geçişi, silme, kopyalama, `.md` indirme ve Slack/Discord/HTTPS webhook aktarımı |
| **Pixel Office Arayüzü** | Koyu stüdyo arayüzü (`Space Grotesk` / `Inter` / `JetBrains Mono`), Playground Önizleme/Ham geçişi, `Ctrl+K` hızlı arama, tek **38.7 KB** sprite atlas (52 → 1 istek), gece/gündüz modu, opsiyonel 8-bit sesler, katlanabilir paneller, TR/EN geçiş ve Demo Modu |
| **Güvenlik Sertleştirmesi** | Varsayılan `127.0.0.1` bind, localhost CORS, statik dosya allowlist, referans path traversal whitelist, SSRF IP ve redirect-hop engeli, Gemini `x-goog-api-key` header ve XSS-güvenli Markdown render |

---

## 26 Ajans Rolü

1. **Strateji & Marka (2):** Strateji Direktörü (`/strateji`), Marka Stratejisti (`/marka`).
2. **Yaratıcı Ekip (4):** Yaratıcı Direktör (`/yaratici`), Copywriter (`/copy`), Art Director (`/art`), Yapımcı (`/yapim`).
3. **Pazarlama & Büyüme (8):** Performans Pazarlama (`/performans`), SEO (`/seo-altyapisi`), E-posta / CRM (`/email`), Growth Hacker (`/growth`), Sosyal Medya (`/sosyal`), İçerik Stratejisti (`/icerik`), Influencer (`/influencer`), Medya Planlama (`/medya`).
4. **Müşteri & Operasyon (5):** Hesap Yöneticisi (`/hesap`), Proje Yöneticisi (`/proje`), Müşteri Başarısı (`/cs`), Kriz İletişimi (`/kriz`), PR (`/pr`).
5. **Analitik, Ürün & Teknik (7):** Analitik (`/analitik`), CFO (`/cfo`), CEO / Ürün (`/ceo`), CTO (`/cto`), Kurmay Başkanı (`/cos`), İstihbarat (`/intel`), Müdür (`/mudur`).

---

## Lisans

- **Ticari Olmayan / Kişisel / Eğitim / Araştırma:** PolyForm Noncommercial License 1.0.0 — [LICENSE](LICENSE).
- **Ticari / Ajans / Startup / Kurumsal Kullanım:** **[getadaai.com](https://getadaai.com)**

[ADA Creative Co.](https://github.com/adacreativeco) tarafından geliştirildi.
