/* memory offline practice engine */
(()=>{const {ranks,suits,symbols,shuffle,deck,node,card,button,area}=window.JACK_LOCAL_UTILS;
function memory(root,done){const cards=shuffle([...ranks.slice(0,8)].flatMap(r=>[r+'S',r+'H']));let open=[],matched=new Set(),attempts=0,busy=false;function render(){root.replaceChildren(node('h3',`${matched.size/2} / 8 pairs · ${attempts} attempts`));const grid=node('div',undefined,'memory-grid');cards.forEach((c,i)=>{const b=button(matched.has(i)||open.includes(i)?c[0]+symbols[c[1]]:'?',()=>{if(busy||matched.has(i)||open.includes(i))return;open.push(i);if(open.length===2){attempts++;if(cards[open[0]][0]===cards[open[1]][0]){open.forEach(x=>matched.add(x));open=[];render();if(matched.size===cards.length)done('win');return}busy=true;render();setTimeout(()=>{open=[];busy=false;if(root.isConnected)render()},650)}else render()});b.disabled=matched.has(i)||open.includes(i);grid.append(b)});root.append(grid)}render()}

window.JACK_LOCAL_GAMES.memory={rules:"Flip two cards to match ranks. Find all eight pairs. Try to minimize attempts.",start:memory};
})();
