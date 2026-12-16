(() => {
const guide=document.querySelector('[data-style-guide]'); if(!guide)return;
const status=guide.querySelector('.sg-status');
const read=key=>getComputedStyle(guide).getPropertyValue('--'+key).trim();
const normalize=value=>{ if(/^#[0-9a-f]{6}$/i.test(value))return value.toUpperCase(); const m=value.match(/^rgb\(\s*(\d+)\s*[, ]\s*(\d+)\s*[, ]\s*(\d+)\s*\)$/); return m?'#'+m.slice(1).map(n=>Number(n).toString(16).padStart(2,'0')).join('').toUpperCase():value; };
function refresh(){guide.querySelectorAll('[data-token]').forEach(card=>{const value=read(card.dataset.token);const swatch=card.querySelector('.sg-swatch');card.querySelector('output').textContent=normalize(value)||'Not set';if(!value)swatch.style.background='transparent';else swatch.style.removeProperty('background');if(value)swatch.style.background='var(--'+card.dataset.token+')';});}
refresh();new MutationObserver(refresh).observe(document.documentElement,{attributes:true,attributeFilter:['data-theme']});
guide.addEventListener('click',async e=>{const b=e.target.closest('button.sg-copy');if(!b)return;const value=b.dataset.copyToken?normalize(read(b.dataset.copyToken)):b.dataset.copyIcon||b.closest('[data-icon]')?.querySelector('svg')?.outerHTML;if(!value)return;try{await navigator.clipboard.writeText(value);status.textContent='Copied: '+(b.hasAttribute('data-copy-svg')?'SVG':value);}catch{status.textContent='Clipboard unavailable. Select and copy the displayed value manually.';}});
})();
