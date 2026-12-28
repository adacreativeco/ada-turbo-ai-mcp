# ADA Turbo v2.0 — Ajans İşletim Sistemi & Pixel Office

<div align="center">

[![MCP](https://img.shields.io/badge/MCP-Model_Context_Protocol-6366f1?style=for-the-badge&logo=anthropic&logoColor=white)](https://modelcontextprotocol.io/)
[![PyPI](https://img.shields.io/pypi/v/ada-turbo-ai-mcp?style=for-the-badge&color=3775A9&logo=pypi&logoColor=white)](https://pypi.org/project/ada-turbo-ai-mcp/)
[![Python](https://img.shields.io/badge/Python-3.10+-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://python.org)
[![Lisans](https://img.shields.io/badge/Lisans-PolyForm_NC-10b981?style=for-the-badge)](LICENSE)
[![Ticari](https://img.shields.io/badge/Ticari_Kullanım-getadaai.com-f97316?style=for-the-badge)](https://getadaai.com)
[![Smithery](https://img.shields.io/badge/Smithery-Hazır-f59e0b?style=for-the-badge)](https://smithery.ai)
[![Vaka Analizi](https://img.shields.io/badge/Vaka_Analizi-ADA_Creative_Co.-0ea5e9?style=for-the-badge&logo=safari&logoColor=white)](https://adacreative.co/vaka-analizleri/ada-turbo-mcp)

<br/>

**🇹🇷 Türkçe Dokümantasyon | 🇺🇸 [English Documentation](README.md)**

<p align="center">
  <strong>IDE ortamınızı tam teşekküllü bir yaratıcı ajansa dönüştürün.</strong><br/>
  ADA Turbo, <strong>ADA Creative Co.</strong> ajans işletim sistemini <strong>26 uzman yapay zeka ajanıyla</strong> <strong>MCP (Model Context Protocol)</strong> üzerinden sunar ve gerçek zamanlı retro CRT <strong>Pixel Office Görselleştiricisi</strong> ile birleştirir.
</p>

</div>

> **Ticari / Ajans / Startup Kullanımı:** Bu açık kaynak repo **PolyForm Noncommercial 1.0.0** lisanslıdır. Ticari, müşteri, ajans veya kurumsal kullanımlar için **[getadaai.com](https://getadaai.com)** üzerinden devam edebilirsiniz.

---

## 🎬 Canlı Piksel Ofis & Animasyon Önizlemesi

<div align="center">
  <img src="animasyonlar/ada-turbo-walk-preview.gif" alt="Piksel Ofis Karakter Yürüme Animasyonları" width="100%" />
</div>

<br/>

| 🏢 Pixel Office Görselleştirici | 🧪 CRT İş Akışı Playground |
| :---: | :---: |
| ![Pixel Office Dashboard](docs/assets/dashboard_screenshot.webp) | ![CRT Workflow Playground](docs/assets/playground_screenshot.webp) |

---

## ⚡ Hızlı Başlangıç

### Seçenek A: `uvx` ile Kurulumsuz Çalıştırma (Önerilen)
```bash
uvx ada-turbo-ai-mcp
```
- Yalnızca web arayüzü: `uvx ada-turbo-ai-mcp --web`
- Port açmadan sadece MCP stdio: `uvx ada-turbo-ai-mcp --no-web`
- Uzak MCP Streamable HTTP: `uvx ada-turbo-ai-mcp --transport streamable-http --mcp-port 8001`

### Seçenek B: Yerel Python / Docker
```bash
git clone https://github.com/adacreativeco/ada-turbo-ai-mcp.git
cd ada-turbo-ai-mcp
pip install -e .
python server.py
```
Docker ile:
```bash
docker build -t ada-turbo .
docker run -p 8001:8001 -v ada_data:/data ada-turbo
```
Tarayıcınızda [http://127.0.0.1:8000](http://127.0.0.1:8000) adresini açın.

---

## 🚀 v2.0 Yenilikleri

- **Güvenlik Sertleştirmesi:** Varsayılan `127.0.0.1` bind, sadece localhost CORS, izinli statik dosya listesi, referans path traversal whitelist, SSRF IP engeli, Gemini `x-goog-api-key` header ve XSS-güvenli Markdown render.
- **MCP SDK v1 & v2 Uyumu + MCP Apps:** `mcp>=2.0` (`MCPServer`) ve `mcp 1.x` (`FastMCP`) ile tam uyumlu. `ui://ada-turbo/pixel-office.html` gömülü MCP App (`ada_ofis`), 11 araç, 5+ kaynak ve 13 slash prompt içerir.
- **Token Tasarruflu Bölüm Dilimleme:** `/copy tagline` çağrısı tüm departman yerine sadece Copywriter bölümünü gönderir (%65–80 token tasarrufu).
- **İngilizce Alias & Serbest Metin Yönlendirme:** `/strategy`, `/brand`, `/creative`, `/seo`, `/crisis`, `/manager` veya doğrudan doğal dil görev tanımı desteklenir.
- **Çoklu Ajan Pipeline'ları (`ada_pipeline`):** `lansman`, `kriz`, `buyume`, `yeni-urun`, `icerik-makinesi`.
- **Kalıcı Marka Profili & Özel Ajanlar:** `.ada-turbo/brand.md` otomatik enjeksiyonu ve `.ada-turbo/agents/*.md` ile özel rol ekleme.
- **Deterministik Araçlar (Sıfır Halüsinasyon):**
  - `ada_cfo_hesapla`: Kesin MRR, NRR, GRR, LTV:CAC, Payback, P&L ve 4 senaryolu Runway hesabı.
  - `ada_seo_denetle`: SSRF korumalı canlı URL SEO denetimi.
  - `ada_marka_domain_kontrol`: Ön DNS domain ve sosyal medya handle kontrolü.
- **Gerçek Token-by-Token LLM Streaming + Ollama / Özel Sağlayıcı:** Gemini, OpenAI, Anthropic Claude, Ollama veya özel OpenAI-uyumlu `base_url` üzerinden `/api/llm-stream`, `.env` anahtar desteği ve token/maliyet göstergesi.
- **Çıktı Saklama & Kanban Onay Panosu:** `draft` → `qc` → `approved` takibi, `.md` indirme ve Slack / Discord / HTTPS webhook dışa aktarma.
- **Modüler Frontend & Sprite Atlas:** 52 sprite strip tek bir **38.7 KB** atlasta (`static/sprite_atlas.png`), gece/gündüz modu, opsiyonel 8-bit sesler, katlanabilir paneller, sayfa yenilemede geçmiş yükleme ve GitHub Pages Demo Modu.

---

## 👥 26 Ajans Rolü (5 Departman)

1. **Strateji & Marka (2):** Strateji Direktörü (`/strateji`), Marka Stratejisti (`/marka`).
2. **Yaratıcı Ekip (4):** Yaratıcı Direktör (`/yaratici`), Copywriter (`/copy`), Art Director (`/art`), Yapımcı (`/yapim`).
3. **Pazarlama & Büyüme (8):** Performans Pazarlama (`/performans`), SEO (`/seo-altyapisi`), E-posta / CRM (`/email`), Growth Hacker (`/growth`), Sosyal Medya (`/sosyal`), İçerik Stratejisti (`/icerik`), Influencer (`/influencer`), Medya Planlama (`/medya`).
4. **Müşteri & Operasyon (5):** Hesap Yöneticisi (`/hesap`), Proje Yöneticisi (`/proje`), Müşteri Başarısı (`/cs`), Kriz İletişimi (`/kriz`), PR (`/pr`).
5. **Analitik, Ürün & Teknik (7):** Analitik (`/analitik`), CFO (`/cfo`), CEO / Ürün (`/ceo`), CTO (`/cto`), Kurmay Başkanı (`/cos`), İstihbarat (`/intel`), Müdür (`/mudur`).

---

## 📄 Lisans

- **Ticari Olmayan / Kişisel / Eğitim / Araştırma:** PolyForm Noncommercial License 1.0.0 — detaylar için [LICENSE](LICENSE).
- **Ticari / Ajans / Startup / Kurumsal Kullanım:** **[getadaai.com](https://getadaai.com)**

**[ADA Creative Co.](https://github.com/adacreativeco)** tarafından ❤️ ile geliştirilmiştir.
