const icons={up:'M12 20V4m-7 7 7-7 7 7',
 sidebar:'M5 4h14q2 0 2 2v12q0 2-2 2H5q-2 0-2-2V6q0-2 2-2M9 4v16M5.8 8h.4m-.4 4h.4',
 down:'M6 9l6 6 6-6',search:'M18 10.5a7.5 7.5 0 1 1-15 0 7.5 7.5 0 1 1 15 0M16 16l5 5',
 book:'M12 6Q7 3 2 5v14q5-2 10 1 5-3 10-1V5q-5-2-10 1v14',
 left:'M15 5l-7 7 7 7',right:'M9 5l7 7-7 7',close:'M6 6l12 12M6 18L18 6',
 network:'M12 7a2.5 2.5 0 1 0-.1 0M5 20a2.5 2.5 0 1 0-.1 0M19 20a2.5 2.5 0 1 0-.1 0M11 7l-5 8m7-8 5 8M8 18h8',
 pie:'M10 3a9 9 0 1 0 11 11H10ZM14 2v8h8a9 9 0 0 0-8-8Z',
 route:'M5 8a2.5 2.5 0 1 0-.1 0M19 21a2.5 2.5 0 1 0-.1 0M8 5.5h9a3.25 3.25 0 1 1 0 6.5H7a3.25 3.25 0 1 0 0 6.5h9',
 cube:'M12 2l9 5v10l-9 5-9-5V7L12 2M3 7l9 5 9-5m-9 5v10',
 full:'M8 3H3v5M16 3h5v5M3 16v5h5m8 0h5v-5',
 plus:'M5 12h14M12 5v14',minus:'M5 12h14',target:'M20 12a8 8 0 1 1-16 0 8 8 0 1 1 16 0M12 1v4m0 14v4M1 12h4m14 0h4M12 10v4m-2-2h4',
 spark:'M10 4q1.3 8 8 9-6.7 1-8 9-1.3-8-8-9 6.7-1 8-9ZM19 2v6m-3-3h6',
 moon:'M21 14A9 9 0 0 1 10 3a9.2 9.2 0 1 0 11 11Z',
 filter:'M3 7h5m4 0h9M3 17h10m4 0h4M12 7a2 2 0 1 1-4 0 2 2 0 1 1 4 0M17 17a2 2 0 1 1-4 0 2 2 0 1 1 4 0',
 star:'M12 2l3 6.5 7 .9-5 5 1.2 7L12 18l-6.2 3.4 1.2-7-5-5 7-.9Z',
 eye:'M2 12C5 6 19 6 22 12 19 18 5 18 2 12ZM12 9.5a2.5 2.5 0 1 0 0 5 2.5 2.5 0 0 0 0-5Z'
}
const icon=k=>'<i><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="'+icons[k]+'"/></svg></i>'
document.querySelectorAll('[data-icon]').forEach(el=>el.outerHTML=icon(el.dataset.icon))
const esc=s=>String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')

