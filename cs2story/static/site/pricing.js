document.getElementById('costs').addEventListener('submit', event => {
 event.preventDefault(); const data=new FormData(event.currentTarget);
 const value=name=>Number(data.get(name));
 const denominator=1-(value('fee')+value('margin'))/100;
 const result=document.getElementById('result');
 if(denominator<=0){result.textContent='Payment percentage and target margin must total less than 100%.';return;}
 const cost=value('review')*value('count')+value('other')+value('fixed');
 const floor=Math.ceil(cost/denominator*100)/100;
 result.textContent=`Planning price floor: $${floor.toFixed(2)} per month at full allowance usage. Validate with real costs and customer feedback before publishing a price.`;
});