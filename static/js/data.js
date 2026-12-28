/* ================================================================
   ADA TURBO v2.0 — CONSTANTS, 26 AGENTS, PIPELINES, MODEL PRESETS
   ================================================================ */
const MAP_W = 900, MAP_H = 970;
const SPRITE_W = 48, SPRITE_H = 57;
const WALK_SPEED = 55;
const WORK_DURATION = 22000;
const WANDER_PAUSE_MIN = 2500, WANDER_PAUSE_MAX = 7000;
const POLL_INTERVAL = 2000;

const AGENTS = [
    // Strategy & Brand (Floor 0)
    { name:"Strateji Direktörü", slug:"strateji-direktoru", dept:"strateji", deskX:180, deskY:88, atlasRow:0, icon:"🧠" },
    { name:"Marka Stratejisti", slug:"marka-stratejisti", dept:"strateji", deskX:410, deskY:88, atlasRow:1, icon:"💎" },
    // Creative (Floor 1)
    { name:"Yaratıcı Direktör", slug:"yaratici-direktor", dept:"creative", deskX:180, deskY:248, atlasRow:2, icon:"💡" },
    { name:"Copywriter", slug:"copywriter", dept:"creative", deskX:300, deskY:248, atlasRow:3, icon:"✍️" },
    { name:"Art Director", slug:"art-director", dept:"creative", deskX:420, deskY:248, atlasRow:4, icon:"🎨" },
    { name:"Yapımcı", slug:"yapimci", dept:"creative", deskX:540, deskY:248, atlasRow:5, icon:"🎬" },
    // Marketing (Floor 3)
    { name:"Performans Pazarlama", slug:"performans-pazarlama", dept:"marketing", deskX:80, deskY:568, atlasRow:6, icon:"🎯" },
    { name:"SEO", slug:"seo", dept:"marketing", deskX:150, deskY:568, atlasRow:7, icon:"🔍" },
    { name:"E-posta / CRM", slug:"e-posta-crm", dept:"marketing", deskX:220, deskY:568, atlasRow:8, icon:"📧" },
    { name:"Growth Hacker", slug:"growth-hacker", dept:"marketing", deskX:290, deskY:568, atlasRow:9, icon:"🚀" },
    { name:"Sosyal Medya", slug:"sosyal-medya", dept:"marketing", deskX:360, deskY:568, atlasRow:10, icon:"💬" },
    { name:"İçerik Stratejisti", slug:"icerik-stratejisti", dept:"marketing", deskX:430, deskY:568, atlasRow:11, icon:"📝" },
    { name:"Influencer", slug:"influencer", dept:"marketing", deskX:500, deskY:568, atlasRow:12, icon:"⭐" },
    { name:"Medya Planlama", slug:"medya-planlama", dept:"marketing", deskX:570, deskY:568, atlasRow:13, icon:"📺" },
    // Operations (Floor 4)
    { name:"Hesap Yöneticisi", slug:"hesap-yoneticisi", dept:"ops", deskX:120, deskY:728, atlasRow:14, icon:"🤝" },
    { name:"Proje Yöneticisi", slug:"proje-yoneticisi", dept:"ops", deskX:210, deskY:728, atlasRow:15, icon:"📋" },
    { name:"Müşteri Başarısı", slug:"musteri-basarisi", dept:"ops", deskX:300, deskY:728, atlasRow:16, icon:"❤️" },
    { name:"Kriz İletişimi", slug:"kriz-iletisimi", dept:"ops", deskX:390, deskY:728, atlasRow:17, icon:"🚨" },
    { name:"PR", slug:"pr", dept:"ops", deskX:480, deskY:728, atlasRow:18, icon:"📣" },
    // Tech & Analytics (Floor 5)
    { name:"Analitik", slug:"analitik", dept:"tech", deskX:90, deskY:888, atlasRow:19, icon:"📊" },
    { name:"CFO", slug:"cfo", dept:"tech", deskX:170, deskY:888, atlasRow:20, icon:"💰" },
    { name:"CEO / Ürün", slug:"ceo-urun", dept:"tech", deskX:250, deskY:888, atlasRow:21, icon:"👑" },
    { name:"CTO", slug:"cto", dept:"tech", deskX:330, deskY:888, atlasRow:22, icon:"🛠️" },
    { name:"Kurmay Başkanı", slug:"kurmay-baskani", dept:"tech", deskX:410, deskY:888, atlasRow:23, icon:"🧭" },
    { name:"İstihbarat", slug:"istihbarat", dept:"tech", deskX:490, deskY:888, atlasRow:24, icon:"🕵️" },
    { name:"Müdür", slug:"mudur", dept:"tech", deskX:570, deskY:888, atlasRow:25, icon:"⚡" },
];

const AGENT_COMMANDS = {
    "strateji-direktoru": { cmd: "/strateji yaratici-brief", task: "Yaratıcı brief hazırlama" },
    "marka-stratejisti": { cmd: "/marka konumlama", task: "Marka konumlama statement hazırlama" },
    "yaratici-direktor": { cmd: "/yaratici konsept", task: "3 alternatif kampanya konsepti geliştirme" },
    "copywriter": { cmd: "/copy tagline", task: "SaaS ürünü için tagline varyasyonları" },
    "art-director": { cmd: "/art kimlik-sistem", task: "Renk paleti ve tipografi rehberi" },
    "yapimci": { cmd: "/yapim butce", task: "Reklam filmi bütçe planı" },
    "performans-pazarlama": { cmd: "/performans kampanya-rapor", task: "ROAS ve CPA optimizasyon analizi" },
    "seo": { cmd: "/seo-altyapisi", task: "Lansman öncesi Core Web Vitals denetimi" },
    "e-posta-crm": { cmd: "/email welcome-sequence", task: "Hoş geldin e-posta otomasyon serisi" },
    "growth-hacker": { cmd: "/growth deney", task: "ICE skoru ile A/B test hipotez planı" },
    "sosyal-medya": { cmd: "/sosyal takvim", task: "LinkedIn ve Instagram içerik planı" },
    "icerik-stratejisti": { cmd: "/icerik atomization", task: "Cornerstone içerik atomizasyon planı" },
    "influencer": { cmd: "/influencer vetting", task: "Mikro-influencer vetting ve bütçe planı" },
    "medya-planlama": { cmd: "/medya plan", task: "Dijital ve açık hava medya planı" },
    "hesap-yoneticisi": { cmd: "/hesap brief-al", task: "Müşteriden iş hedefleri ve brief alımı" },
    "proje-yoneticisi": { cmd: "/proje plan", task: "SMART milestones ve teslimat takvimi" },
    "musteri-basarisi": { cmd: "/cs saglik", task: "Müşteri NPS ve sağlık skoru analizi" },
    "kriz-iletisimi": { cmd: "/kriz holding-statement", task: "Acil durum holding statement hazırlama" },
    "pr": { cmd: "/pr basin-bulteni", task: "5W prensipli lansman basın bülteni" },
    "analitik": { cmd: "/analitik aylik-rapor", task: "3-Tier KPI modeli ile performans raporu" },
    "cfo": { cmd: "/cfo runway", task: "MRR ve burn-rate runway senaryo modeli" },
    "ceo-urun": { cmd: "/ceo roadmap", task: "RICE sıralı ürün roadmap planı" },
    "cto": { cmd: "/cto mimari-karar", task: "Architecture Decision Record (ADR) hazırlama" },
    "kurmay-baskani": { cmd: "/cos sync", task: "Ekipler arası çelişki ve OKR sync raporu" },
    "istihbarat": { cmd: "/intel rakip-monitor", task: "SWOT analizi ve rakip pazar haritalama" },
    "mudur": { cmd: "/mudur", task: "Genel ajans operasyon özeti" }
};

const ZONES = {
    strateji:  { x: 40, y: 70,  w: 630, h: 23 },
    creative:  { x: 40, y: 230, w: 630, h: 23 },
    marketing: { x: 40, y: 550, w: 630, h: 23 },
    ops:       { x: 40, y: 710, w: 630, h: 23 },
    tech:      { x: 40, y: 870, w: 630, h: 23 },
};

const MEETING_SEATS = [
    { x: 270, y: 380 }, { x: 320, y: 380 }, { x: 370, y: 380 }, { x: 420, y: 380 },
    { x: 270, y: 445 }, { x: 320, y: 445 }, { x: 370, y: 445 }, { x: 420, y: 445 },
    { x: 220, y: 410 }, { x: 470, y: 410 }
];

const DEPT_COLORS = {
    strateji: 'var(--c-strategy)',
    creative: 'var(--c-creative)',
    marketing: 'var(--c-marketing)',
    ops: 'var(--c-ops)',
    tech: 'var(--c-tech)',
};

const AI_PRESETS = {
    gemini: ['gemini-2.5-flash', 'gemini-2.5-pro', 'gemini-2.0-flash'],
    openai: ['gpt-4.1-mini', 'gpt-4.1', 'o4-mini', 'gpt-4o-mini'],
    anthropic: ['claude-sonnet-4-20250514', 'claude-3-5-haiku-20241022'],
    ollama: ['llama3.2', 'qwen2.5:7b', 'mistral', 'gemma3'],
    custom: ['openai/gpt-4.1-mini', 'anthropic/claude-sonnet-4', 'deepseek/deepseek-chat']
};

const DEMO_PIPELINES = [
    { id: 'lansman', title_tr: 'Ürün / Marka Lansmanı', title_en: 'Product / Brand Launch', agents: ['Strateji Direktörü', 'Marka Stratejisti', 'Copywriter', 'Art Director', 'Performans Pazarlama'] },
    { id: 'kriz', title_tr: 'Kriz Yönetimi & İletişim', title_en: 'Crisis Management & Comms', agents: ['Kriz İletişimi', 'PR', 'Müşteri Başarısı', 'CEO / Ürün'] },
    { id: 'buyume', title_tr: 'Büyüme & Dönüşüm Sprinti', title_en: 'Growth & Conversion Sprint', agents: ['Analitik', 'Growth Hacker', 'SEO', 'E-posta / CRM'] },
    { id: 'yeni-urun', title_tr: 'Yeni Ürün Keşif & Fizibilite', title_en: 'New Product Discovery & Feasibility', agents: ['İstihbarat', 'CEO / Ürün', 'CFO', 'CTO'] },
    { id: 'icerik-makinesi', title_tr: 'İçerik Atomizasyon Motoru', title_en: 'Content Atomization Engine', agents: ['İçerik Stratejisti', 'Copywriter', 'Sosyal Medya', 'E-posta / CRM'] }
];

const DESK_ITEMS = {
    "strateji-direktoru": `<svg viewBox="0 0 12 12" width="12" height="12"><path d="M2,2 L2,11 M2,2 L10,4 L2,6" stroke="#4a2e1b" stroke-width="1" fill="#785ec5" stroke-linejoin="round"/></svg>`,
    "marka-stratejisti": `<svg viewBox="0 0 12 12" width="12" height="12"><polygon points="6,1 10,4 6,11 2,4" fill="#5cb8ff" stroke="#2266aa" stroke-width="1"/></svg>`,
    "yaratici-direktor": `<svg viewBox="0 0 12 12" width="12" height="12"><rect x="2" y="3" width="8" height="6" fill="#e2b13c" stroke="#8c661b" stroke-width="1"/><rect x="4" y="2" width="4" height="2" fill="#e2b13c"/></svg>`,
    "copywriter": `<svg viewBox="0 0 12 12" width="12" height="12"><rect x="4" y="4" width="4" height="6" fill="#d4a35c" stroke="#7c5321" stroke-width="1"/><line x1="4" y1="2" x2="5" y2="4" stroke="#ff4444" stroke-width="1"/><line x1="7" y1="1" x2="6" y2="4" stroke="#4444ff" stroke-width="1"/></svg>`,
    "art-director": `<svg viewBox="0 0 12 12" width="12" height="12"><ellipse cx="6" cy="6" rx="5" ry="4" fill="#edd0be" stroke="#8d6c55" stroke-width="1"/><circle cx="4" cy="5" r="1" fill="#ff3333"/><circle cx="6" cy="4" r="1" fill="#33cc33"/><circle cx="8" cy="6" r="1" fill="#3333ff"/></svg>`,
    "yapimci": `<svg viewBox="0 0 12 12" width="12" height="12"><rect x="2" y="4" width="8" height="6" fill="#222" stroke="#000" stroke-width="1"/><rect x="2" y="2" width="8" height="2" fill="#eee" stroke="#222" stroke-width="1"/><line x1="4" y1="2" x2="6" y2="4" stroke="#222" stroke-width="1"/></svg>`,
    "performans-pazarlama": `<svg viewBox="0 0 12 12" width="12" height="12"><circle cx="6" cy="6" r="5" fill="white" stroke="#ff3333" stroke-width="2"/><circle cx="6" cy="6" r="2" fill="#ff3333"/></svg>`,
    "seo": `<svg viewBox="0 0 12 12" width="12" height="12"><circle cx="5" cy="5" r="3" fill="none" stroke="#666" stroke-width="1.5"/><line x1="7.5" y1="7.5" x2="11" y2="11" stroke="#4a2e1b" stroke-width="2"/></svg>`,
    "e-posta-crm": `<svg viewBox="0 0 12 12" width="12" height="12"><rect x="1" y="3" width="10" height="6" fill="white" stroke="#444" stroke-width="1"/><polygon points="1,3 6,6 11,3" fill="none" stroke="#444" stroke-width="1"/></svg>`,
    "growth-hacker": `<svg viewBox="0 0 12 12" width="12" height="12"><path d="M6,1 L9,5 L9,9 L3,9 L3,5 Z" fill="#ff4444" stroke="#990000" stroke-width="1"/><rect x="4" y="9" width="4" height="2" fill="#ffcc00"/></svg>`,
    "sosyal-medya": `<svg viewBox="0 0 12 12" width="12" height="12"><rect x="2" y="2" width="8" height="6" rx="2" fill="#34d399" stroke="#10b981" stroke-width="1"/><polygon points="4,8 4,11 7,8" fill="#34d399" stroke="#10b981" stroke-width="1"/></svg>`,
    "icerik-stratejisti": `<svg viewBox="0 0 12 12" width="12" height="12"><rect x="3" y="2" width="6" height="8" fill="#ef4444" stroke="#b91c1c" stroke-width="1"/><line x1="5" y1="4" x2="7" y2="4" stroke="white"/><line x1="5" y1="6" x2="7" y2="6" stroke="white"/></svg>`,
    "influencer": `<svg viewBox="0 0 12 12" width="12" height="12"><polygon points="6,1 8,4 11,4 9,7 10,10 6,8 2,10 3,7 1,4 4,4" fill="#fbbf24" stroke="#d97706" stroke-width="1"/></svg>`,
    "medya-planlama": `<svg viewBox="0 0 12 12" width="12" height="12"><rect x="2" y="3" width="8" height="7" fill="white" stroke="#3b82f6" stroke-width="1"/><rect x="2" y="1" width="8" height="2" fill="#3b82f6"/><line x1="4" y1="5" x2="8" y2="5" stroke="#ccc"/><line x1="4" y1="7" x2="8" y2="7" stroke="#ccc"/></svg>`,
    "hesap-yoneticisi": `<svg viewBox="0 0 12 12" width="12" height="12"><path d="M2,2 L10,2 L10,6 C10,9 6,11 6,11 C6,11 2,9 2,6 Z" fill="#b45309" stroke="#78350f" stroke-width="1"/></svg>`,
    "proje-yoneticisi": `<svg viewBox="0 0 12 12" width="12" height="12"><rect x="3" y="2" width="6" height="8" fill="#d97706" stroke="#92400e" stroke-width="1"/><rect x="4" y="4" width="4" height="5" fill="white"/><rect x="5" y="1" width="2" height="1.5" fill="#6b7280"/></svg>`,
    "musteri-basarisi": `<svg viewBox="0 0 12 12" width="12" height="12"><path d="M6,10 L2,6 C1,4 3,1 6,4 C9,1 11,4 10,6 Z" fill="#ec4899" stroke="#be185d" stroke-width="1"/></svg>`,
    "kriz-iletisimi": `<svg viewBox="0 0 12 12" width="12" height="12"><rect x="4" y="6" width="4" height="4" fill="#4b5563"/><ellipse cx="6" cy="4" rx="3" ry="2" fill="#ef4444" stroke="#b91c1c" stroke-width="1"/></svg>`,
    "pr": `<svg viewBox="0 0 12 12" width="12" height="12"><path d="M2,5 L4,5 L8,2 L8,10 L4,7 L2,7 Z" fill="#4b5563" stroke="#1f2937" stroke-width="1"/><path d="M8,4 C9,5 9,7 8,8" fill="none" stroke="#1f2937" stroke-width="1"/></svg>`,
    "analitik": `<svg viewBox="0 0 12 12" width="12" height="12"><path d="M2,2 L2,11 L2,2 L10,4 L2,6" stroke="#4a2e1b" stroke-width="1" fill="#facc15"/><path d="M3,5 L5,4 L7,5" fill="none" stroke="#b45309" stroke-width="1"/></svg>`,
    "cfo": `<svg viewBox="0 0 12 12" width="12" height="12"><circle cx="6" cy="6" r="4.5" fill="#fbbf24" stroke="#d97706" stroke-width="1"/><circle cx="6" cy="6" r="2" fill="#f59e0b" stroke="none"/></svg>`,
    "ceo-urun": `<svg viewBox="0 0 12 12" width="12" height="12"><rect x="3" y="4" width="6" height="6" fill="#ef4444" stroke="#b91c1c" stroke-width="1"/><polygon points="4,1 5,3 6,1 7,3 8,1 8,4 4,4" fill="#fbbf24" stroke="#d97706" stroke-width="0.5"/></svg>`,
    "cto": `<svg viewBox="0 0 12 12" width="12" height="12"><rect x="2" y="2" width="8" height="8" fill="#4b5563" stroke="#1f2937" stroke-width="1"/><circle cx="4" cy="4" r="1" fill="#10b981"/><circle cx="4" cy="7" r="1" fill="#ef4444"/></svg>`,
    "kurmay-baskani": `<svg viewBox="0 0 12 12" width="12" height="12"><path d="M3,2 L9,2 L8,7 L4,7 Z" fill="#3b82f6" stroke="#1d4ed8" stroke-width="1"/><rect x="5" y="7" width="2" height="3" fill="#3b82f6"/><rect x="4" y="9" width="4" height="1" fill="#1d4ed8"/></svg>`,
    "istihbarat": `<svg viewBox="0 0 12 12" width="12" height="12"><rect x="2" y="3" width="3" height="6" fill="#374151" stroke="#111827" stroke-width="1"/><rect x="7" y="3" width="3" height="6" fill="#374151" stroke="#111827" stroke-width="1"/><rect x="5" y="5" width="2" height="2" fill="#4b5563"/></svg>`,
    "mudur": `<svg viewBox="0 0 12 12" width="12" height="12"><rect x="3" y="2" width="6" height="8" fill="#10b981" stroke="#047857" stroke-width="1"/><line x1="5" y1="4" x2="7" y2="4" stroke="white"/><line x1="5" y1="6" x2="7" y2="6" stroke="white"/></svg>`
};
