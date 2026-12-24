import { ArrowUpRight, MapPin, ShieldCheck, TicketCheck, TrainFront } from 'lucide-react';

function RailwayArt() {
  return <svg className="railway-art" viewBox="0 0 720 340" fill="none" aria-hidden="true">
    <defs>
      <linearGradient id="trainBody" x1="150" y1="130" x2="510" y2="280" gradientUnits="userSpaceOnUse"><stop stopColor="#f23b45" /><stop offset="1" stopColor="#bf1325" /></linearGradient>
      <linearGradient id="glass" x1="425" y1="142" x2="507" y2="207" gradientUnits="userSpaceOnUse"><stop stopColor="#33434a" /><stop offset="1" stopColor="#12252b" /></linearGradient>
      <linearGradient id="ground" x1="330" y1="270" x2="330" y2="340" gradientUnits="userSpaceOnUse"><stop stopColor="#e5e0da" /><stop offset="1" stopColor="#f7f5f2" /></linearGradient>
    </defs>
    <circle cx="468" cy="145" r="133" fill="#efebe5" /><circle cx="468" cy="145" r="109" stroke="#e1dcd5" strokeDasharray="3 7" />
    <path d="M74 224V148H119V124H153V224M163 224V96H190V74H202V96H232V224M245 224V147H286V224M534 224V111H562V86H585V111H612V224M624 224V156H672V224" stroke="#d7d0c8" strokeWidth="1.5" />
    <path d="M181 112H216M181 125H216M181 138H216M181 151H216M545 132H600M545 147H600M545 162H600M545 177H600M86 164H108M86 178H108M636 169H660" stroke="#d7d0c8" strokeWidth="2" />
    <path d="M0 282L720 236V340H0V282Z" fill="url(#ground)" />
    <path d="M0 309L720 261M0 321L720 273" stroke="#bbb7b0" strokeWidth="3" />
    {Array.from({ length: 19 }, (_, i) => <path key={i} d={`M${i * 43 - 20} ${329 - i * 2.85}l20 -28`} stroke="#c9c4bd" strokeWidth="5" />)}
    <path d="M38 259L469 230L567 254L122 292L38 259Z" fill="#1a252c" opacity=".1" />
    <g transform="rotate(-4 340 220)">
      <path d="M-30 143H368L383 154V252H-30V143Z" fill="#e6e5e0" />
      <path d="M-30 146H368V166H-30V146Z" fill="#d92032" />
      <path d="M-30 214H379V244H-30V214Z" fill="#d62031" />
      {Array.from({ length: 8 }, (_, i) => <rect key={i} x={i * 48 - 22} y="177" width="33" height="27" rx="4" fill="#36474c" />)}
      <path d="M-30 248H378V262H-30V248Z" fill="#727875" />
      <path d="M362 138H438C461 138 477 153 494 175L549 231C560 245 550 260 532 262H364V138Z" fill="url(#trainBody)" />
      <path d="M395 149H438C453 149 464 160 476 177L488 194H396V149Z" fill="url(#glass)" />
      <path d="M395 149V194H423V149M454 153L473 194" stroke="#f05259" strokeWidth="4" />
      <path d="M370 209H506L519 222H370V209Z" fill="#f5f2ec" />
      <path d="M373 244H552C551 255 543 261 532 262H373V244Z" fill="#bfc1ba" />
      <path d="M485 229H511M526 229H536" stroke="#fff4da" strokeWidth="6" strokeLinecap="round" />
      <path d="M390 236H417" stroke="#951526" strokeWidth="3" strokeLinecap="round" />
      <circle cx="69" cy="260" r="11" fill="#414a4d" /><circle cx="315" cy="260" r="11" fill="#414a4d" /><circle cx="425" cy="260" r="11" fill="#414a4d" />
      <path d="M383 137L397 120H430L442 137M401 119L386 101H417L427 119" stroke="#69736f" strokeWidth="4" />
    </g>
    <path d="M77 54H320M123 71H268M12 116H110" stroke="#e1dad2" strokeWidth="2" strokeLinecap="round" />
    <circle cx="579" cy="54" r="5" fill="#d72835" /><path d="M583 58L602 77" stroke="#d72835" />
  </svg>;
}
export function Hero() {
  return <section className="hero">
    <div className="hero-copy"><div className="eyebrow"><span /> БЛИЖЕ К ВАШИМ ПЛАНАМ</div><h1>Хорошая поездка<br />начинается <span>здесь.</span></h1><p>Выберите направление. Найдите свой поезд.<br className="desktop-break" /> А мы поможем занять лучшее место.</p><div className="hero-caption"><TrainFront size={17} /> Железная дорога · пассажирские перевозки</div></div>
    <div className="hero-visual"><RailwayArt /><div className="art-label"><span className="art-dot" /><span>Вперёд, к новым историям</span><ArrowUpRight size={17} /></div></div>
  </section>;
}
export function Benefits() {
  return <section className="benefits" aria-label="О сервисе"><div><span className="benefit-icon"><MapPin size={22} /></span><div><h3>От станции до станции</h3><p>Все остановки и время в одном месте</p></div></div><div><span className="benefit-icon"><TicketCheck size={22} /></span><div><h3>Ваше место — ваш выбор</h3><p>Наглядная схема и понятная стоимость</p></div></div><div><span className="benefit-icon"><ShieldCheck size={22} /></span><div><h3>Планы под контролем</h3><p>Брони и их статусы в личном кабинете</p></div></div></section>;
}
