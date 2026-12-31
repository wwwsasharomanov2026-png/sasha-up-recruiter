import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
let handler;
const env={TELEGRAM_RECRUITER_BOT_TOKEN:'TEST',TELEGRAM_RECRUITER_WEBHOOK_SECRET:'TEST_SECRET',CLOUDFLARE_AI_TOKEN:'TEST_CF',CLOUDFLARE_ACCOUNT_ID:'TEST_ACCOUNT',SUPABASE_SERVICE_ROLE_KEY:'TEST_ADMIN'};
globalThis.Deno={env:{get:k=>env[k]},serve:fn=>handler=fn};
const state=new Map();let sends=[],modelCalls=[],mode='ok';
globalThis.fetch=async (url,op={})=>{
  url=String(url);
  if(url.startsWith('https://api.telegram.org/botTEST/')){if(url.endsWith('/sendMessage'))sends.push(JSON.parse(op.body));return Response.json({ok:true});}
  if(url.startsWith('https://kkxfgdjzwtfcnkzdbawt.supabase.co/rest/v1/recruiter_conversations?')){
    if(op.method==='POST'){const data=JSON.parse(op.body);state.set(data.telegram_chat_id,data);return new Response(null,{status:201});}
    const id=Number(url.match(/telegram_chat_id=eq\.(\d+)/)[1]);return Response.json(state.has(id)?[state.get(id)]:[]);
  }
  if(url.startsWith('https://api.cloudflare.com/client/v4/accounts/TEST_ACCOUNT/ai/run/')){
    modelCalls.push(JSON.parse(op.body));
    if(mode==='429')return Response.json({success:false},{status:429});
    if(mode==='500')return Response.json({success:false},{status:500});
    if(mode==='empty')return Response.json({result:{response:''}});
    return Response.json({success:true,result:{response:'Тестовый содержательный ответ.'}});
  }
  throw Error('unexpected URL '+url);
};
await import('./bot.mjs');assert.ok(handler);
let seq=0;const secret=createHash('sha256').update('TEST_SECRET').digest('hex');
const send=async (text,chatId=123,id=++seq)=>{
  sends=[];modelCalls=[];
  const response=await handler(new Request('https://test.invalid/',{method:'POST',headers:{'x-telegram-bot-api-secret-token':secret},body:JSON.stringify({update_id:id,message:{chat:{id:chatId},from:{id:chatId},text}})}));
  assert.equal(response.status,200);assert.equal((await response.json()).ok,true);return sends.at(-1)?.text;
};
let r=await send('/start');assert.match(r,/AI-помощник/);assert.equal(modelCalls.length,0);
r=await send('Кто ты?');assert.match(r,/не выдаю себя/);assert.equal(modelCalls.length,0);
r=await send('Что такое Travel Advantage?');assert.match(r,/клубной моделью/);assert.equal(modelCalls.length,0);
r=await send('Чем отличается MWR Life от Travel Advantage?');assert.match(r,/доход не гарантирован/);assert.equal(modelCalls.length,0);
r=await send('Спасибо!');assert.equal(r,'Пожалуйста 🙂');assert.equal(modelCalls.length,0);
r=await send('Скинь презентацию');assert.match(r,/youtu.be\/OP2wdFYtX1o/);assert.equal(modelCalls.length,0);
r=await send('Что такое баллы лояльности?');assert.match(r,/не равны гарантированной/);assert.equal(modelCalls.length,0);
r=await send('Не интересно');assert.equal(r,'Понял, больше не буду навязываться.');assert.equal(modelCalls.length,0);assert.equal(state.get(123).lead_profile.lead_stage,'closed');
r=await send('Сколько стоит подписка Elite?',124);assert.match(r,/В какой стране/);assert.equal(modelCalls.length,0);
r=await send('Беларусь',124);assert.equal(state.get(124).lead_profile.country_confirmed,true);assert.equal(state.get(124).lead_profile.country,'Беларусь');
r=await send('Какая цена Elite?',124);assert.match(r,/нет подтверждённой текущей цены/);assert.doesNotMatch(r,/\$\d/);assert.equal(modelCalls.length,0);
r=await send('В Турцию хочу поехать в отель',124);assert.equal(state.get(124).lead_profile.country,'Беларусь');assert.equal(modelCalls.length,1);
r=await send('Турция',125);assert.equal(state.get(125).lead_profile.country_confirmed,false);
r=await send('Я из России',125);assert.equal(state.get(125).lead_profile.country,'Россия');assert.equal(state.get(125).lead_profile.country_confirmed,true);
mode='429';r=await send('Есть ли хорошие отели в Дубае?',124);assert.match(r,/не буду выдумывать цену/);assert.equal(modelCalls.length,1);assert.ok(modelCalls[0].messages[0].content.length<21000);
mode='500';r=await send('Как рассчитывается партнёрский бонус?',124);assert.match(r,/Доход не гарантирован/);assert.equal(modelCalls.length,1);assert.ok(modelCalls[0].messages[0].content.length<50000);assert.match(modelCalls[0].messages[0].content,/V\.26\.2/);
mode='empty';r=await send('Расскажи о членстве подробнее',124);assert.match(r,/условия всегда проверяй/);assert.equal(modelCalls.length,1);
mode='ok';r=await send('Можно ли сравнить два варианта отдыха?',124);assert.equal(r,'Тестовый содержательный ответ.');assert.equal(modelCalls.length,1);
const dupId=++seq;await send('Спасибо!',124,dupId);r=await send('Спасибо!',124,dupId);assert.equal(r,undefined);
const invalid=await handler(new Request('https://test.invalid/',{method:'POST',body:'{}'}));assert.equal(invalid.status,401);
await send('/reset',124);assert.deepEqual(state.get(124).lead_profile,{});
console.log('PASS: 21 mock scenarios; no live network, no live conversation writes or model usage.');
