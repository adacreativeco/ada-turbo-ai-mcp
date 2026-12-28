"""Single source of truth for all 26 ADA Turbo agents, commands, aliases, intents, and pipelines."""

from __future__ import annotations

# Canonical Turkish command -> reference department slug
COMMAND_MAP: dict[str, str] = {
    # Strateji & Marka
    "/strateji": "strateji-marka",
    "/marka": "strateji-marka",
    # Yaratıcı Ekip
    "/yaratici": "yaratici-ekip",
    "/copy": "yaratici-ekip",
    "/art": "yaratici-ekip",
    "/yapim": "yaratici-ekip",
    # Pazarlama & Büyüme
    "/performans": "pazarlama-buyume",
    "/seo-altyapisi": "pazarlama-buyume",
    "/email": "pazarlama-buyume",
    "/growth": "pazarlama-buyume",
    "/sosyal": "pazarlama-buyume",
    "/icerik": "pazarlama-buyume",
    "/influencer": "pazarlama-buyume",
    "/medya": "pazarlama-buyume",
    # Müşteri & Operasyon
    "/hesap": "musteri-operasyon",
    "/proje": "musteri-operasyon",
    "/cs": "musteri-operasyon",
    "/kriz": "musteri-operasyon",
    "/pr": "musteri-operasyon",
    # Analitik, Ürün & Teknik
    "/analitik": "analitik-urun-teknik",
    "/cfo": "analitik-urun-teknik",
    "/ceo": "analitik-urun-teknik",
    "/cto": "analitik-urun-teknik",
    "/cos": "analitik-urun-teknik",
    "/intel": "analitik-urun-teknik",
    "/mudur": "analitik-urun-teknik",
}

# English & shorthand aliases -> canonical command
COMMAND_ALIASES: dict[str, str] = {
    "/strategy": "/strateji",
    "/brand": "/marka",
    "/creative": "/yaratici",
    "/cd": "/yaratici",
    "/copywriter": "/copy",
    "/design": "/art",
    "/art-director": "/art",
    "/producer": "/yapim",
    "/production": "/yapim",
    "/performance": "/performans",
    "/ads": "/performans",
    "/seo": "/seo-altyapisi",
    "/mail": "/email",
    "/crm": "/email",
    "/social": "/sosyal",
    "/content": "/icerik",
    "/media": "/medya",
    "/account": "/hesap",
    "/project": "/proje",
    "/pm": "/proje",
    "/customer-success": "/cs",
    "/crisis": "/kriz",
    "/analytics": "/analitik",
    "/data": "/analitik",
    "/finance": "/cfo",
    "/product": "/ceo",
    "/tech": "/cto",
    "/chief": "/cos",
    "/intelligence": "/intel",
    "/manager": "/mudur",
    "/orchestrator": "/mudur",
}

# Canonical command -> Turkish agent display name (matches Pixel Office AGENTS)
COMMAND_TO_AGENT: dict[str, str] = {
    "/strateji": "Strateji Direktörü",
    "/marka": "Marka Stratejisti",
    "/yaratici": "Yaratıcı Direktör",
    "/copy": "Copywriter",
    "/art": "Art Director",
    "/yapim": "Yapımcı",
    "/performans": "Performans Pazarlama",
    "/seo-altyapisi": "SEO",
    "/email": "E-posta / CRM",
    "/growth": "Growth Hacker",
    "/sosyal": "Sosyal Medya",
    "/icerik": "İçerik Stratejisti",
    "/influencer": "Influencer",
    "/medya": "Medya Planlama",
    "/hesap": "Hesap Yöneticisi",
    "/proje": "Proje Yöneticisi",
    "/cs": "Müşteri Başarısı",
    "/kriz": "Kriz İletişimi",
    "/pr": "PR",
    "/analitik": "Analitik",
    "/cfo": "CFO",
    "/ceo": "CEO / Ürün",
    "/cto": "CTO",
    "/cos": "Kurmay Başkanı",
    "/intel": "İstihbarat",
    "/mudur": "Müdür",
}

# Canonical command -> frontend sprite/DOM slug (matches static/js/data.js AGENTS)
COMMAND_TO_SLUG: dict[str, str] = {
    "/strateji": "strateji-direktoru",
    "/marka": "marka-stratejisti",
    "/yaratici": "yaratici-direktor",
    "/copy": "copywriter",
    "/art": "art-director",
    "/yapim": "yapimci",
    "/performans": "performans-pazarlama",
    "/seo-altyapisi": "seo",
    "/email": "e-posta-crm",
    "/growth": "growth-hacker",
    "/sosyal": "sosyal-medya",
    "/icerik": "icerik-stratejisti",
    "/influencer": "influencer",
    "/medya": "medya-planlama",
    "/hesap": "hesap-yoneticisi",
    "/proje": "proje-yoneticisi",
    "/cs": "musteri-basarisi",
    "/kriz": "kriz-iletisimi",
    "/pr": "pr",
    "/analitik": "analitik",
    "/cfo": "cfo",
    "/ceo": "ceo-urun",
    "/cto": "cto",
    "/cos": "kurmay-baskani",
    "/intel": "istihbarat",
    "/mudur": "mudur",
}

AGENT_SLUG_TO_NAME: dict[str, str] = {
    slug: COMMAND_TO_AGENT[cmd] for cmd, slug in COMMAND_TO_SLUG.items()
}

AGENT_SLUG_TO_COMMAND: dict[str, str] = {
    slug: cmd for cmd, slug in COMMAND_TO_SLUG.items()
}

AGENT_NAME_TO_SLUG: dict[str, str] = {
    name: slug for slug, name in AGENT_SLUG_TO_NAME.items()
}

# Exact H2 section headings in references/*.md for token-efficient slicing
COMMAND_TO_SECTION_HEADINGS: dict[str, dict[str, tuple[str, ...]]] = {
    "/strateji": {"tr": ("Strateji Direktörü",), "en": ("Strategy Director",)},
    "/marka": {"tr": ("Marka Stratejisti",), "en": ("Brand Strategist",)},
    "/yaratici": {"tr": ("Yaratıcı Direktör",), "en": ("Creative Director",)},
    "/copy": {"tr": ("Copywriter",), "en": ("Copywriter",)},
    "/art": {"tr": ("Art Director",), "en": ("Art Director",)},
    "/yapim": {"tr": ("Yapımcı / Producer", "Yapımcı"), "en": ("Producer",)},
    "/performans": {"tr": ("Performans Pazarlama",), "en": ("Performance Marketing",)},
    "/seo-altyapisi": {"tr": ("SEO",), "en": ("SEO",)},
    "/email": {"tr": ("E-posta & CRM Pazarlama", "E-posta"), "en": ("Email & CRM Marketing", "Email")},
    "/growth": {"tr": ("Growth Hacker",), "en": ("Growth Hacker",)},
    "/sosyal": {"tr": ("Sosyal Medya Yöneticisi", "Sosyal Medya"), "en": ("Social Media Manager", "Social Media")},
    "/icerik": {"tr": ("İçerik Stratejisti",), "en": ("Content Strategist",)},
    "/influencer": {"tr": ("Influencer & Partnership", "Influencer"), "en": ("Influencer & Partnership", "Influencer")},
    "/medya": {"tr": ("Medya Planlama & Satın Alma", "Medya Planlama"), "en": ("Media Planning & Buying", "Media Planning")},
    "/hesap": {"tr": ("Hesap Yöneticisi",), "en": ("Account Manager",)},
    "/proje": {"tr": ("Proje Yöneticisi",), "en": ("Project Manager",)},
    "/cs": {"tr": ("Müşteri Başarısı (CS)", "Müşteri Başarısı"), "en": ("Customer Success (CS)", "Customer Success")},
    "/kriz": {"tr": ("Kriz İletişimi",), "en": ("Crisis Communication",)},
    "/pr": {"tr": ("PR & Kurumsal İletişim", "PR"), "en": ("PR & Corporate Communication", "PR")},
    "/analitik": {"tr": ("Analitik & Raporlama", "Analitik"), "en": ("Analytics & Reporting", "Analytics")},
    "/cfo": {"tr": ("CFO / Finans", "CFO"), "en": ("CFO / Finance", "CFO")},
    "/ceo": {"tr": ("CEO / Ürün Müdürü", "CEO"), "en": ("CEO / Product Manager", "CEO")},
    "/cto": {"tr": ("CTO / Teknoloji Müdürü", "CTO"), "en": ("CTO / Chief Technology Officer", "CTO")},
    "/cos": {"tr": ("Kurmay Başkanı (CoS)", "Kurmay Başkanı"), "en": ("Chief of Staff (CoS)", "Chief of Staff")},
    "/intel": {"tr": ("İstihbarat / Intel", "İstihbarat"), "en": ("Intelligence / Intel", "Intelligence")},
    "/mudur": {"tr": ("Müdür (Orchestrator)", "Müdür"), "en": ("Manager (Orchestrator)", "Manager")},
}

REFERENCE_TITLES: dict[str, str] = {
    "strateji-marka": "Strateji & Marka (Strateji Direktörü, Marka Stratejisti)",
    "yaratici-ekip": "Yaratıcı Ekip (Yaratıcı Direktör, Copywriter, Art Director, Yapımcı)",
    "pazarlama-buyume": "Pazarlama & Büyüme (Performans, SEO, Email, Growth, Sosyal, İçerik, Influencer, Medya)",
    "musteri-operasyon": "Müşteri & Operasyon (Hesap, Proje, CS, Kriz, PR)",
    "analitik-urun-teknik": "Analitik, Ürün & Teknik (Analitik, CFO, CEO, CTO, CoS, Intel, Müdür)",
}

REFERENCE_TITLES_EN: dict[str, str] = {
    "strateji-marka": "Strategy & Brand (Strategy Director, Brand Strategist)",
    "yaratici-ekip": "Creative Team (Creative Director, Copywriter, Art Director, Producer)",
    "pazarlama-buyume": "Marketing & Growth (Performance, SEO, Email, Growth, Social, Content, Influencer, Media)",
    "musteri-operasyon": "Client & Operations (Account, Project, CS, Crisis, PR)",
    "analitik-urun-teknik": "Analytics, Product & Tech (Analytics, CFO, CEO, CTO, CoS, Intel, Manager)",
}

SLUG_MAP_EN: dict[str, str] = {
    "strateji-marka": "strategy-brand",
    "yaratici-ekip": "creative-team",
    "pazarlama-buyume": "marketing-growth",
    "musteri-operasyon": "client-operations",
    "analitik-urun-teknik": "analytics-product-tech",
}

VALID_REFERENCE_SLUGS: frozenset[str] = frozenset(SLUG_MAP_EN.keys())
EN_SLUG_TO_TR: dict[str, str] = {v: k for k, v in SLUG_MAP_EN.items()}

# Natural-language keyword router (TR + EN) for free-text prompts
INTENT_KEYWORDS: dict[str, tuple[str, ...]] = {
    "/cfo": (
        "runway", "burn rate", "mrr", "arr", "nrr", "grr", "ltv", "cac", "payback",
        "p&l", "ebitda", "fiyat", "pricing", "bütçe", "budget", "finans", "finance",
        "kasa", "gelir gider", "birim ekonomi", "unit economics",
    ),
    "/copy": (
        "tagline", "slogan", "headline", "başlık", "copy", "metin", "reklam metni",
        "landing page", "cta", "script", "senaryo", "ux writing", "mikro metin",
    ),
    "/strateji": (
        "strateji", "strategy", "yaratıcı brief", "creative brief", "brief", "insight",
        "içgörü", "big idea", "segmentasyon", "persona", "journey", "ölçüm framework",
        "post-mortem",
    ),
    "/marka": (
        "marka", "brand", "konumlama", "positioning", "naming", "isim", "manifesto",
        "ton of voice", "tone of voice", "rebranding", "kimlik brief", "marka hikayesi",
    ),
    "/yaratici": (
        "yaratıcı", "creative", "konsept", "concept", "kalite kontrol", "qc", "sunum",
        "brief dağıt", "round",
    ),
    "/art": (
        "art director", "görsel", "visual", "logo", "tasarım sistemi", "design system",
        "moodboard", "renk paleti", "color palette", "tipografi", "typography", "layout",
    ),
    "/yapim": (
        "yapım", "prodüksiyon", "production", "treatment", "casting", "çekim", "video bütçe",
        "post-prod", "animasyon brief", "ses brief", "reklam filmi",
    ),
    "/performans": (
        "performans", "performance", "roas", "cpa", "cpc", "ctr", "google ads", "meta ads",
        "linkedin ads", "paid", "reklam kampanya", "bidding",
    ),
    "/seo-altyapisi": (
        "seo", "core web vitals", "lcp", "cls", "inp", "sitemap", "robots.txt",
        "meta tag", "arama motoru", "organik", "schema", "backlink", "canonical",
    ),
    "/email": (
        "email", "e-posta", "eposta", "crm", "newsletter", "bülten", "welcome sequence",
        "nurture", "win-back", "abandoned", "deliverability", "kvkk", "gdpr", "esp",
    ),
    "/growth": (
        "growth", "büyüme", "funnel", "a/b test", "ice score", "aktivasyon", "activation",
        "retention", "referral", "viral", "churn", "deney", "experiment",
    ),
    "/sosyal": (
        "sosyal medya", "social media", "instagram", "linkedin", "tiktok", "twitter",
        "x post", "reels", "community", "topluluk", "yayın takvimi",
    ),
    "/icerik": (
        "içerik", "content", "pillar", "cornerstone", "blog", "makale", "atomization",
        "repurposing", "thought leader", "editöryal",
    ),
    "/influencer": (
        "influencer", "creator", "içerik üreticisi", "vetting", "ambassador",
        "sponsorluk", "partnership", "iş birliği",
    ),
    "/medya": (
        "medya plan", "media plan", "tv", "ooh", "açık hava", "programmatic",
        "post-buy", "grp", "reach", "frekans",
    ),
    "/hesap": (
        "hesap", "account", "müşteri brief", "client brief", "qbr", "status raporu",
        "toplantı notu", "onay süreci", "eskalasyon",
    ),
    "/proje": (
        "proje", "project", "timeline", "takvim", "milestone", "risk kaydı", "kapasite",
        "retro", "sprint", "gantt",
    ),
    "/cs": (
        "müşteri başarısı", "customer success", "nps", "sağlık skoru", "health score",
        "save call", "expansion", "upsell", "ticket sentiment", "müşteri churn",
        "churn analizi", "churn uyarısı", "müşteri kaybı",
    ),
    "/kriz": (
        "kriz", "crisis", "downtime", "kesinti", "sızıntı", "breach", "holding statement",
        "acil durum", "itibar", "skandal",
    ),
    "/pr": (
        "pr", "basın bülteni", "press release", "medya kiti", "media kit", "sözcü",
        "haber", "gazeteci", "duyuru",
    ),
    "/analitik": (
        "analitik", "analytics", "ga4", "kpi", "dashboard", "attribution", "cohort",
        "aylık rapor", "monthly report", "tahmin", "forecast", "veri",
    ),
    "/ceo": (
        "ceo", "ürün", "product", "roadmap", "yol haritası", "rice", "pitch",
        "paydaş", "stakeholder", "karar matrisi", "vizyon",
    ),
    "/cto": (
        "cto", "teknik borç", "tech debt", "mimari", "architecture", "adr", "scale",
        "ölçek", "altyapı", "build vs buy", "disaster recovery", "postgres", "redis",
    ),
    "/cos": (
        "kurmay", "chief of staff", "okr", "çelişki", "haftalık sync", "alignment",
    ),
    "/intel": (
        "istihbarat", "intel", "rakip", "competitor", "swot", "pazar trend",
        "market trend", "fırsat radar",
    ),
    "/mudur": (
        "müdür", "manager", "orkestrasyon", "orchestrator", "genel özet", "ajans raporu",
        "weekly incident",
    ),
}

# Pre-configured multi-agent orchestration pipelines
PIPELINES: dict[str, dict] = {
    "lansman": {
        "aliases": ("launch", "product-launch", "urun-lansmani"),
        "title_tr": "Ürün / Marka Lansmanı",
        "title_en": "Product / Brand Launch",
        "description_tr": "Stratejiden kreatif üretime ve performans medya planına tam lansman zinciri.",
        "description_en": "Full launch chain from strategy and positioning to creative production and paid media.",
        "steps": [
            ("/strateji yaratici-brief", "Kampanya stratejisi ve yaratıcı brief oluştur", "Create campaign strategy and creative brief"),
            ("/marka konumlama", "Konumlama cümlesi ve temel farklılaşma mesajını yaz", "Write positioning statement and differentiation"),
            ("/copy tagline", "Tagline ve landing page başlık varyasyonları üret", "Produce tagline and landing headline variations"),
            ("/art kampanya-gorsel", "Ana görsel (key visual) ve tasarım sistemi yönünü belirle", "Define key visual direction and design system"),
            ("/performans kampanya-rapor", "Lansman reklam kanalları ve KPI hedef planını çıkar", "Outline launch ad channels and KPI targets"),
        ],
    },
    "kriz": {
        "aliases": ("crisis", "incident", "kriz-yonetimi"),
        "title_tr": "Kriz Yönetimi & İletişim",
        "title_en": "Crisis Management & Comms",
        "description_tr": "Acil holding statement, basın koordinasyonu, müşteri iletişimi ve liderlik kararı.",
        "description_en": "Emergency holding statement, press coordination, customer outreach, and leadership alignment.",
        "steps": [
            ("/kriz holding-statement", "Acil durum holding statement ve eylem planı hazırla", "Draft emergency holding statement and action plan"),
            ("/pr basin-bulteni", "Basın ve paydaş SSS / açıklama metnini yaz", "Draft press and stakeholder Q&A statement"),
            ("/cs churn-uyari", "Mevcut müşteriler için proaktif bilgilendirme mesajı hazırla", "Prepare proactive outreach for existing customers"),
            ("/ceo karar", "Yönetim kararı ve sonraki 48 saat iletişim onay planını çıkar", "Define executive decision and 48-hour approval plan"),
        ],
    },
    "buyume": {
        "aliases": ("growth", "growth-sprint", "buyume-sprint"),
        "title_tr": "Büyüme & Dönüşüm Sprinti",
        "title_en": "Growth & Conversion Sprint",
        "description_tr": "Funnel teşhisi, ICE deney listesi, performans optimizasyonu ve CRM otomasyonu.",
        "description_en": "Funnel diagnostics, ICE experiment backlog, paid optimization, and CRM retention flow.",
        "steps": [
            ("/analitik funnel", "Funnel darboğazlarını ve Tier 1/2/3 KPI'ları analiz et", "Analyze funnel bottlenecks and Tier 1/2/3 KPIs"),
            ("/growth deney", "ICE skorlamalı A/B test deney listesi oluştur", "Create ICE-scored A/B test experiment backlog"),
            ("/seo-altyapisi", "Teknik SEO ve dönüşüm sayfası kontrol listesi hazırla", "Prepare technical SEO and landing page checklist"),
            ("/email welcome-sequence", "Aktivasyon ve retention e-posta akışını tasarla", "Design activation and retention email flow"),
        ],
    },
    "yeni-urun": {
        "aliases": ("new-product", "product-discovery", "urun-kesif"),
        "title_tr": "Yeni Ürün Keşif & Fizibilite",
        "title_en": "New Product Discovery & Feasibility",
        "description_tr": "Pazar istihbaratı, ürün yol haritası, birim ekonomi ve teknik mimari kararı.",
        "description_en": "Market intelligence, product roadmap, unit economics, and technical architecture ADR.",
        "steps": [
            ("/intel rakip-monitor", "Rakip haritası ve SWOT fırsat analizini çıkar", "Produce competitor map and SWOT opportunity analysis"),
            ("/ceo roadmap", "RICE skorlamalı MVP yol haritası oluştur", "Create RICE-scored MVP roadmap"),
            ("/cfo birim-ekonomi", "Fiyatlandırma ve birim ekonomi varsayımlarını modelle", "Model pricing and unit economics assumptions"),
            ("/cto mimari-karar", "Teknik mimari kararı (ADR) ve risk listesini hazırla", "Draft Architecture Decision Record (ADR) and risks"),
        ],
    },
    "icerik-makinesi": {
        "aliases": ("content-engine", "content-machine", "icerik-uretim"),
        "title_tr": "İçerik Atomizasyon Motoru",
        "title_en": "Content Atomization Engine",
        "description_tr": "Tek bir cornerstone fikirden blog, sosyal medya, bülten ve video senaryosu üretimi.",
        "description_en": "Turn one cornerstone idea into blog, social posts, newsletter, and video script.",
        "steps": [
            ("/icerik atomization", "Cornerstone içerik ve dağıtım planı oluştur", "Create cornerstone content and atomization plan"),
            ("/copy body", "Ana makale/landing gövde metnini yaz", "Write main article/landing body copy"),
            ("/sosyal takvim", "LinkedIn, X ve Instagram haftalık paylaşım takvimini çıkar", "Produce weekly LinkedIn, X, and Instagram calendar"),
            ("/email newsletter", "Bülten özeti ve konu satırı varyasyonlarını hazırla", "Prepare newsletter summary and subject lines"),
        ],
    },
}


def resolve_pipeline_key(name: str) -> str | None:
    """Resolve a Turkish/English pipeline name or alias to its canonical key."""
    if not name:
        return None
    norm = name.strip().lower().lstrip("/")
    if norm in PIPELINES:
        return norm
    for key, info in PIPELINES.items():
        if norm in info.get("aliases", ()):
            return key
    return None
