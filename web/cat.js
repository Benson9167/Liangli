// 原创 7 态动态 SVG 小猫状态机
// States: chill | focus | working | tired | melted | firefight | boss

window.renderLiangliCat = function renderLiangliCat(state) {
  const fur = "url(#ginger)";
  const furDark = "#d98236";
  const belly = "#fff3e2";
  const blush = "#f79c9c";
  const line = "#57351f";

  if (state === "melted") {
    // 🥞 摊成猫饼拒接新活
    return `
      <svg viewBox="0 0 220 160" xmlns="http://www.w3.org/2000/svg">
        <ellipse cx="110" cy="138" rx="88" ry="12" fill="rgba(59,44,34,0.12)"/>
        <!-- 拒接小木牌 -->
        <g transform="translate(152, 40) rotate(8)">
          <rect x="20" y="34" width="6" height="46" rx="3" fill="#a87444" stroke="${line}" stroke-width="2.2"/>
          <rect x="-6" y="4" width="58" height="34" rx="7" fill="#fff7e8" stroke="${line}" stroke-width="2.4"/>
          <text x="23" y="25" text-anchor="middle" font-size="11.5" font-weight="800" fill="#dc4545">满载拒接</text>
        </g>
        <!-- 融化猫饼本体 -->
        <g class="cat-body-breathe">
          <path d="M26 126 C26 98, 52 88, 108 88 C158 88, 186 102, 186 126 C186 138, 152 140, 108 140 C56 140, 26 138, 26 126 Z" fill="${fur}" stroke="${line}" stroke-width="3"/>
          <!-- 摊平耳朵 -->
          <path d="M52 94 L42 74 L68 88 Z" fill="${fur}" stroke="${line}" stroke-width="3" stroke-linejoin="round"/>
          <path d="M134 90 L154 76 L148 96 Z" fill="${fur}" stroke="${line}" stroke-width="3" stroke-linejoin="round"/>
          <!-- 额头条纹 -->
          <path d="M92 90 L92 100 M102 89 L102 101 M112 90 L112 100" stroke="${furDark}" stroke-width="3" stroke-linecap="round"/>
          <!-- 蚊香晕眼 -->
          <circle cx="80" cy="112" r="7" fill="none" stroke="${line}" stroke-width="2.4"/>
          <circle cx="80" cy="112" r="2.2" fill="${line}"/>
          <circle cx="122" cy="112" r="7" fill="none" stroke="${line}" stroke-width="2.4"/>
          <circle cx="122" cy="112" r="2.2" fill="${line}"/>
          <!-- 吐小舌头 -->
          <path d="M95 121 Q101 126 107 121" fill="none" stroke="${line}" stroke-width="2.5" stroke-linecap="round"/>
          <path d="M98 123 Q101 134 105 123 Z" fill="#f47272" stroke="${line}" stroke-width="1.8"/>
          <!-- 软趴趴小爪 -->
          <ellipse cx="48" cy="133" rx="13" ry="6" fill="${belly}" stroke="${line}" stroke-width="2.5"/>
          <ellipse cx="152" cy="133" rx="13" ry="6" fill="${belly}" stroke="${line}" stroke-width="2.5"/>
        </g>
        <!-- 飘灵魂小云 -->
        <g class="cat-steam">
          <path d="M100 66 Q94 52 106 44 Q118 38 112 24" fill="none" stroke="#9aa7bd" stroke-width="2.5" stroke-linecap="round" stroke-dasharray="4 4"/>
        </g>
      </svg>
    `;
  }

  if (state === "chill") {
    // 🌞 躺平晒太阳
    return `
      <svg viewBox="0 0 220 160" xmlns="http://www.w3.org/2000/svg">
        <!-- 太阳光晕 -->
        <circle cx="182" cy="30" r="18" fill="#fde047" opacity="0.85"/>
        <g stroke="#f59e0b" stroke-width="2.6" stroke-linecap="round" opacity="0.75">
          <line x1="182" y1="4" x2="182" y2="9"/>
          <line x1="156" y1="30" x2="161" y2="30"/>
          <line x1="163" y1="12" x2="167" y2="16"/>
          <line x1="163" y1="48" x2="167" y2="44"/>
        </g>
        <ellipse cx="106" cy="136" rx="74" ry="12" fill="rgba(59,44,34,0.1)"/>
        <!-- 翘尾巴 -->
        <path class="cat-tail" d="M156 120 Q188 104 180 84" fill="none" stroke="${line}" stroke-width="13" stroke-linecap="round"/>
        <path class="cat-tail" d="M156 120 Q188 104 180 84" fill="none" stroke="#ffa954" stroke-width="8" stroke-linecap="round"/>
        <!-- 团成毛球睡大觉 -->
        <g class="cat-body-breathe">
          <ellipse cx="106" cy="112" rx="60" ry="30" fill="${fur}" stroke="${line}" stroke-width="3"/>
          <ellipse cx="108" cy="120" rx="38" ry="16" fill="${belly}"/>
          <!-- 头 -->
          <circle cx="72" cy="96" r="28" fill="${fur}" stroke="${line}" stroke-width="3"/>
          <path d="M50 78 L46 56 L68 70 Z" fill="${fur}" stroke="${line}" stroke-width="3" stroke-linejoin="round"/>
          <path d="M84 70 L100 56 L98 80 Z" fill="${fur}" stroke="${line}" stroke-width="3" stroke-linejoin="round"/>
          <!-- 眯眯笑眼 -->
          <path d="M58 95 Q64 89 70 95" fill="none" stroke="${line}" stroke-width="2.8" stroke-linecap="round"/>
          <path d="M78 95 Q84 89 90 95" fill="none" stroke="${line}" stroke-width="2.8" stroke-linecap="round"/>
          <ellipse cx="56" cy="103" rx="5" ry="3" fill="${blush}" opacity="0.7"/>
          <ellipse cx="91" cy="103" rx="5" ry="3" fill="${blush}" opacity="0.7"/>
          <path d="M69 103 Q74 108 79 103" fill="none" stroke="${line}" stroke-width="2.3" stroke-linecap="round"/>
          <!-- 前爪垫下巴 -->
          <ellipse cx="64" cy="123" rx="12" ry="7" fill="${belly}" stroke="${line}" stroke-width="2.5"/>
          <ellipse cx="86" cy="123" rx="12" ry="7" fill="${belly}" stroke="${line}" stroke-width="2.5"/>
        </g>
        <!-- 漂浮 Zzz -->
        <text x="114" y="64" font-size="14" font-weight="800" fill="#d98236" class="cat-steam">z</text>
        <text x="128" y="48" font-size="18" font-weight="800" fill="#e07a3b" class="cat-steam">Z</text>
      </svg>
    `;
  }

  // 通用坐姿猫底盘（focus / working / tired / firefight / boss）
  let headExtras = "";
  let eyes = `
    <circle cx="94" cy="74" r="5" fill="${line}"/>
    <circle cx="92.5" cy="72" r="1.8" fill="#fff"/>
    <circle cx="126" cy="74" r="5" fill="${line}"/>
    <circle cx="124.5" cy="72" r="1.8" fill="#fff"/>
  `;
  let mouth = `<path d="M104 84 Q110 89 116 84" fill="none" stroke="${line}" stroke-width="2.4" stroke-linecap="round"/>`;
  let props = "";
  let furStyle = "";

  if (state === "focus") {
    // 🎧 戴耳机开干
    headExtras = `
      <path d="M68 72 C68 26, 152 26, 152 72" fill="none" stroke="#2c9b6f" stroke-width="7" stroke-linecap="round"/>
      <rect x="61" y="64" width="13" height="24" rx="6" fill="#68dabc" stroke="${line}" stroke-width="2.5"/>
      <rect x="146" y="64" width="13" height="24" rx="6" fill="#68dabc" stroke="${line}" stroke-width="2.5"/>
      <text x="166" y="48" font-size="17" fill="#2c9b6f" font-weight="800" class="cat-steam">♪</text>
    `;
  } else if (state === "working") {
    // 💦 认真冒小汗
    eyes = `
      <path d="M88 67 L100 71" stroke="${line}" stroke-width="2.6" stroke-linecap="round"/>
      <path d="M132 67 L120 71" stroke="${line}" stroke-width="2.6" stroke-linecap="round"/>
      <circle cx="95" cy="76" r="4.8" fill="${line}"/>
      <circle cx="93.5" cy="74" r="1.6" fill="#fff"/>
      <circle cx="125" cy="76" r="4.8" fill="${line}"/>
      <circle cx="123.5" cy="74" r="1.6" fill="#fff"/>
    `;
    mouth = `<path d="M105 85 L115 85" stroke="${line}" stroke-width="2.5" stroke-linecap="round"/>`;
    headExtras = `
      <path class="cat-sweat" d="M150 56 Q158 68 150 74 Q142 68 150 56 Z" fill="#60a5fa" stroke="${line}" stroke-width="2"/>
    `;
    props = `
      <rect x="82" y="118" width="56" height="24" rx="5" fill="#e2e8f0" stroke="${line}" stroke-width="2.4"/>
      <circle cx="110" cy="130" r="3.5" fill="#94a3b8"/>
    `;
  } else if (state === "tired") {
    // ☕ 叼咖啡黑眼圈
    eyes = `
      <ellipse cx="94" cy="80" rx="9" ry="4.5" fill="#7c6f9b" opacity="0.45"/>
      <ellipse cx="126" cy="80" rx="9" ry="4.5" fill="#7c6f9b" opacity="0.45"/>
      <circle cx="94" cy="74" r="6" fill="#fff" stroke="${line}" stroke-width="2.2"/>
      <circle cx="94" cy="74" r="2.2" fill="${line}"/>
      <circle cx="126" cy="74" r="6" fill="#fff" stroke="${line}" stroke-width="2.2"/>
      <circle cx="126" cy="74" r="2.2" fill="${line}"/>
    `;
    mouth = `<path d="M103 87 Q110 83 117 87" fill="none" stroke="${line}" stroke-width="2.4" stroke-linecap="round"/>`;
    props = `
      <g transform="translate(136, 102)">
        <rect x="0" y="10" width="26" height="24" rx="5" fill="#fff" stroke="${line}" stroke-width="2.4"/>
        <path d="M26 15 C34 15, 34 27, 26 27" fill="none" stroke="${line}" stroke-width="2.4"/>
        <rect x="4" y="14" width="18" height="7" rx="2" fill="#6b4423"/>
        <path class="cat-steam" d="M8 6 Q5 -2 10 -8 M17 6 Q14 -2 19 -8" fill="none" stroke="#a8a29e" stroke-width="2.2" stroke-linecap="round"/>
      </g>
    `;
  } else if (state === "firefight") {
    // 🚨 红灯炸毛救火猫
    furStyle = `
      <path d="M68 62 L56 54 L66 72 L54 78 L68 84" fill="${fur}" stroke="${line}" stroke-width="2.5" stroke-linejoin="round"/>
      <path d="M152 62 L164 54 L154 72 L166 78 L152 84" fill="${fur}" stroke="${line}" stroke-width="2.5" stroke-linejoin="round"/>
    `;
    eyes = `
      <path d="M85 64 L102 71" stroke="${line}" stroke-width="3" stroke-linecap="round"/>
      <path d="M135 64 L118 71" stroke="${line}" stroke-width="3" stroke-linecap="round"/>
      <circle cx="95" cy="76" r="5" fill="${line}"/>
      <circle cx="94" cy="74" r="1.8" fill="#fff"/>
      <circle cx="125" cy="76" r="5" fill="${line}"/>
      <circle cx="124" cy="74" r="1.8" fill="#fff"/>
    `;
    mouth = `<ellipse cx="110" cy="87" rx="6" ry="5" fill="#ef4444" stroke="${line}" stroke-width="2.2"/>`;
    headExtras = `
      <g class="cat-siren" transform="translate(97, 15)">
        <rect x="2" y="21" width="22" height="6" rx="2" fill="#475569" stroke="${line}" stroke-width="2"/>
        <path d="M5 21 C5 7, 21 7, 21 21 Z" fill="#ef4444" stroke="${line}" stroke-width="2.2"/>
        <line x1="13" y1="-2" x2="13" y2="4" stroke="#ef4444" stroke-width="2.6" stroke-linecap="round"/>
        <line x1="-2" y1="8" x2="3" y2="11" stroke="#ef4444" stroke-width="2.6" stroke-linecap="round"/>
        <line x1="28" y1="8" x2="23" y2="11" stroke="#ef4444" stroke-width="2.6" stroke-linecap="round"/>
      </g>
    `;
  } else if (state === "boss") {
    // 😎 墨镜收工大佬猫
    eyes = `
      <rect x="78" y="65" width="29" height="17" rx="5" fill="#1e293b" stroke="${line}" stroke-width="2.4"/>
      <rect x="113" y="65" width="29" height="17" rx="5" fill="#1e293b" stroke="${line}" stroke-width="2.4"/>
      <line x1="107" y1="72" x2="113" y2="72" stroke="${line}" stroke-width="2.8"/>
      <line x1="83" y1="70" x2="91" y2="70" stroke="#94a3b8" stroke-width="2" stroke-linecap="round"/>
      <line x1="118" y1="70" x2="126" y2="70" stroke="#94a3b8" stroke-width="2" stroke-linecap="round"/>
    `;
    mouth = `<path d="M102 86 Q111 94 121 84" fill="none" stroke="${line}" stroke-width="2.6" stroke-linecap="round"/>`;
    headExtras = `
      <g class="cat-sparkle">
        <path d="M46 36 L49 45 L58 48 L49 51 L46 60 L43 51 L34 48 L43 45 Z" fill="#facc15"/>
        <path d="M174 28 L176 35 L183 37 L176 39 L174 46 L172 39 L165 37 L172 35 Z" fill="#f59e0b"/>
      </g>
    `;
    props = `
      <g transform="translate(148, 102)">
        <circle cx="16" cy="18" r="15" fill="#fef08a" stroke="#ca8a04" stroke-width="2.5"/>
        <text x="16" y="23" text-anchor="middle" font-size="14" font-weight="800" fill="#a16207">✓</text>
      </g>
    `;
  }

  return `
    <svg viewBox="0 0 220 160" xmlns="http://www.w3.org/2000/svg">
      <ellipse cx="110" cy="144" rx="56" ry="10" fill="rgba(59,44,34,0.12)"/>
      <!-- 尾巴 -->
      <path class="cat-tail" d="M142 128 Q174 114 166 88" fill="none" stroke="${line}" stroke-width="13" stroke-linecap="round"/>
      <path class="cat-tail" d="M142 128 Q174 114 166 88" fill="none" stroke="#ffa954" stroke-width="8" stroke-linecap="round"/>
      <!-- 身体 -->
      <g class="cat-body-breathe">
        <ellipse cx="110" cy="118" rx="40" ry="30" fill="${fur}" stroke="${line}" stroke-width="3"/>
        <ellipse cx="110" cy="124" rx="23" ry="18" fill="${belly}"/>
        <!-- 小爪子 -->
        <ellipse cx="88" cy="138" rx="11" ry="7" fill="${belly}" stroke="${line}" stroke-width="2.6"/>
        <ellipse cx="132" cy="138" rx="11" ry="7" fill="${belly}" stroke="${line}" stroke-width="2.6"/>
      </g>
      <!-- 头部 -->
      <g class="${state === "focus" ? "cat-head-bob" : ""}">
        ${furStyle}
        <!-- 耳朵 -->
        <path d="M78 58 L70 30 L98 46 Z" fill="${fur}" stroke="${line}" stroke-width="3" stroke-linejoin="round"/>
        <path d="M80 51 L76 38 L91 47 Z" fill="${blush}" opacity="0.65"/>
        <path d="M142 58 L150 30 L122 46 Z" fill="${fur}" stroke="${line}" stroke-width="3" stroke-linejoin="round"/>
        <path d="M140 51 L144 38 L129 47 Z" fill="${blush}" opacity="0.65"/>
        <!-- 脸 -->
        <ellipse cx="110" cy="74" rx="42" ry="34" fill="${fur}" stroke="${line}" stroke-width="3"/>
        <ellipse cx="110" cy="88" rx="20" ry="12" fill="#fff4dc" opacity=".8"/>
        <!-- 额头橘猫三道杠 -->
        <path d="M101 44 L101 53 M110 42 L110 54 M119 44 L119 53" stroke="${furDark}" stroke-width="3" stroke-linecap="round"/>
        <!-- 腮红 -->
        <ellipse cx="82" cy="83" rx="6" ry="3.5" fill="${blush}" opacity="0.6"/>
        <ellipse cx="138" cy="83" rx="6" ry="3.5" fill="${blush}" opacity="0.6"/>
        <!-- 胡须 -->
        <path d="M62 76 L76 78 M62 84 L76 83 M158 76 L144 78 M158 84 L144 83" stroke="${line}" stroke-width="2" stroke-linecap="round" opacity="0.7"/>
        ${eyes}
        <!-- 小鼻子 -->
        <polygon points="107,79 113,79 110,83" fill="#e57373"/>
        ${mouth}
        ${headExtras}
      </g>
      ${props}
    </svg>
  `;
};


// 用分层矢量山景衬托前景。颜色随 CSS 主题切换，无需重新加载。
window.renderCatLandscape = function () {
  const pines = (positions) => positions.map(([x,y,size]) =>
    `<use href="#pine" transform="translate(${x} ${y}) scale(${size})"/>`).join("");
  const flowers = Array.from({length: 37}, (_, i) => {
    const x = (i * 89) % 400;
    const y = 181 + (i * 19) % 62 + (x > 100 && x < 300 ? 19 : 0);
    return `<use href="#bloom" transform="translate(${x} ${y}) scale(${.5+i%4*.23})"/>`;
  }).join("");
  return `<svg viewBox="0 0 400 265" preserveAspectRatio="none" width="100%" height="100%">
    <defs>
      <linearGradient id="ginger" x2=".25" y2="1"><stop stop-color="#ffca79"/><stop offset="1" stop-color="#f49946"/></linearGradient>
      <linearGradient id="sky" x2="0" y2="1"><stop stop-color="var(--sky)"/><stop offset=".58" stop-color="var(--horizon)"/></linearGradient>
      <radialGradient id="aura"><stop stop-color="#fffece"/><stop offset="1" stop-color="#fff1b1" stop-opacity="0"/></radialGradient>
      <g id="pine"><path d="M0 0v-12" stroke="currentColor" stroke-width="3"/>
        <path fill="currentColor" d="M0-64L-11-36L-6-38L-16-20L-9-23L-21-5Q-2-1 19-6L10-23L15-20L6-38L11-36Z"/></g>
      <g id="bloom"><path d="M0 5l-2-4M0 6l2-4" stroke="var(--grove)"/><path d="M-3 0h6M0-3v6" stroke="#fffacd" stroke-width="2.5" stroke-linecap="round"/><circle r="1.5" fill="#f4ab38"/></g>
    </defs>
    <path fill="url(#sky)" d="M0 0H400V265H0Z"/>
    <g class="daylight"><circle cx="291" cy="83" r="96" fill="url(#aura)"/><circle cx="291" cy="83" r="29" fill="#fffde2"/>
      <path fill="#fffdf2" opacity=".75" d="M-12 82q14-24 34-14q17-32 48 0q15-5 29 8Q67 83-12 82M316 97q12-13 24-8q16-21 37-6q12-7 30 9Z"/>
      <path d="M98 53q5-1 8 4q2-6 8-7M117 62q5-2 7 2q2-5 7-5" fill="none" stroke="#ac7954" stroke-width="1.7" stroke-linecap="round"/>
    </g>
    <g class="nightlight" fill="#fff0ba">
      <circle cx="291" cy="76" r="79" fill="url(#aura)" opacity=".26"/>
      <path d="M299 49A25 25 0 1 0 317 85A27 27 0 0 1 299 49"/>
      ${Array.from({length:34},(_,i)=>`<circle cx="${i*73%400}" cy="${i*59%109}" r="${.5+i%4*.25}"/>`).join("")}
    </g>
    <path fill="var(--far)" d="M0 92L48 106L84 94L150 122L212 100L240 111L280 98L313 108L388 75L400 79V198H0Z"/>
    <path fill="var(--ridge)" d="M0 108Q45 97 145 140Q216 164 319 116Q370 90 400 95V205H0Z"/>
    <path fill="var(--field)" d="M0 125Q81 114 177 148Q285 140 400 122V265H0Z"/>
    <path fill="var(--path)" d="M102 135Q44 140 98 151T95 199H126Q158 160 103 148T102 135"/>
    <g transform="translate(88 111)">
      <path fill="#fff0cc" d="M0 10L10 0H30V23H0Z"/><path fill="#bc6440" d="M-3 11L8-2H31L40 11H18L8 2L0 11Z"/>
      <path fill="#915032" d="M17 11H37V23H17ZM5 15H11V23H5Z"/><path stroke="#ffdc83" stroke-width="5" d="M22 17h3m4 0h3"/>
    </g>
    <g color="var(--grove)">${pines([[16,141,.92],[52,138,.58],[68,135,.39],[132,140,.32],[306,142,.45],[322,139,.56],[349,141,.87],[382,136,.7]])}</g>
    <path fill="var(--meadow)" d="M0 148Q120 177 217 158Q360 127 400 136V265H0Z"/>
    <path fill="var(--field)" d="M0 178Q166 142 400 170V265H0Z"/>
    <g color="var(--near)">${pines([[-3,171,1.5],[26,172,.84],[364,173,.93],[398,164,1.65]])}</g>
    <path fill="var(--meadow)" d="M0 163Q199 218 400 156V265H0Z"/>
    <path fill="var(--grove)" d="M0 185Q30 181 60 212Q269 227 400 173V265H0Z"/>
    <g class="blooms">${flowers}</g>
  </svg>`;
};
