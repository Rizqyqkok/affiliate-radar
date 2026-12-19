/**
 * Builds the 1-click Quick-Fill Bookmarklet URL.
 *
 * Strictly user-initiated: reads only public metadata / visible text on the
 * current browser tab (JSON-LD, OpenGraph, title, visible Rp price & sold count)
 * and opens Affiliate Radar with the form pre-filled for the user to review & save.
 * Never reads cookies, tokens, or private endpoints.
 */
export function buildQuickFillBookmarklet(appOrigin = "http://localhost:5173") {
  const origin = appOrigin.replace(/\/$/, "");
  // Keep compact & self-contained so it fits comfortably in every browser bookmark bar.
  const code = `(function(){
var d=document,h=location.hostname.toLowerCase(),u=location.href;
var plat=h.indexOf("shopee")>-1?"Shopee":(h.indexOf("tiktok")>-1?"TikTok Shop":"");
var meta=function(s){var e=d.querySelector(s);return e?e.getAttribute("content")||"":""};
var name="",brand="",img="",price="",rating="",sold="";
var scripts=d.querySelectorAll('script[type="application/ld+json"]');
for(var i=0;i<scripts.length;i++){
  try{
    var j=JSON.parse(scripts[i].textContent||"{}");
    var arr=Array.isArray(j)?j:[j];
    for(var k=0;k<arr.length;k++){
      var it=arr[k];
      if(!it||it["@type"]!=="Product")continue;
      if(!name&&it.name)name=String(it.name);
      if(!brand&&it.brand)brand=typeof it.brand==="string"?it.brand:(it.brand.name||"");
      if(!img&&it.image)img=Array.isArray(it.image)?(it.image[0]||""):String(it.image);
      if(!price&&it.offers){
        var o=Array.isArray(it.offers)?it.offers[0]:it.offers;
        price=String((o&&(o.price||o.lowPrice))||"");
      }
      if(!rating&&it.aggregateRating&&it.aggregateRating.ratingValue)rating=String(it.aggregateRating.ratingValue);
    }
  }catch(_){}
}
if(!name)name=meta('meta[property="og:title"]')||(d.querySelector("h1")?d.querySelector("h1").innerText:"")||d.title||"";
name=name.replace(/\\s*[|\\-]\\s*(Shopee Indonesia|Shopee|TikTok Shop).*$/i,"").replace(/^Jual\\s+/i,"").trim();
if(!img)img=meta('meta[property="og:image"]');
if(!price)price=meta('meta[property="product:price:amount"]');
var txt=(d.body&&d.body.innerText?d.body.innerText:"").slice(0,12000);
if(!price){
  var pm=txt.match(/Rp\\s*([0-9][0-9.]{2,})/);
  if(pm)price=pm[1].replace(/\\./g,"");
}
price=String(price).replace(/[^0-9.]/g,"");
var sm=txt.match(/([0-9]+(?:[.,][0-9]+)?)\\s*(rb|k)?\\+?\\s*(?:terjual|sold)/i);
if(sm){
  var n=parseFloat(sm[1].replace(",","."));
  if(sm[2])n=Math.round(n*1000);
  if(!isNaN(n)&&n>=0)sold=String(Math.round(n));
}
if(!rating){
  var rm=txt.match(/([0-5][.,][0-9])\\s*(?:\\/\\s*5|dari\\s*5)/i);
  if(rm)rating=rm[1].replace(",",".");
}
var q=new URLSearchParams({quick_add:"1",url:u});
if(plat)q.set("platform",plat);
if(name)q.set("name",name.slice(0,450));
if(brand)q.set("brand",brand.slice(0,140));
if(img&&/^https?:\\/\\//i.test(img))q.set("image",img);
if(price)q.set("price",price);
if(rating)q.set("rating",rating);
if(sold)q.set("sold",sold);
window.open("${origin}/products?"+q.toString(),"_blank");
})();`.replace(/\n\s*/g, "");

  return `javascript:${code}`;
}
