const {test}=require('node:test');const assert=require('node:assert/strict');const fs=require('node:fs');const os=require('node:os');const path=require('node:path');
const {message,reserve}=require('./message.cjs');
const mid='a'.repeat(32),recipient='76561198000000001';
const data={match:{map:'de_cache',teams:{a:'Roster A',b:'Roster B'}},score:{a:13,b:7},complete:false,players:[{id:recipient,kills:9,deaths:16,assists:8,adr:65.4,headshot_percent:55.6}]};
test('links to the correct match and recipient and labels partial data',()=>{const text=message(data,'http://127.0.0.1:8000',mid,recipient);assert.ok(text.includes('/matches/'+mid+'?player='+recipient));assert.ok(text.includes('(partial recording)'));assert.ok(text.includes('9 K / 16 D / 8 A'));});
test('refuses recipients absent from match and invalid identifiers',()=>{assert.throws(()=>message(data,'http://localhost',mid,'76561190000000000'));assert.throws(()=>message(data,'http://localhost','../secret',recipient));});
test('exclusive delivery reservation prevents duplicate attempts',()=>{const dir=fs.mkdtempSync(path.join(os.tmpdir(),'cs2bot-'));const file=path.join(dir,'receipt.json');try{reserve(file);assert.throws(()=>reserve(file),{code:'EEXIST'});assert.equal(JSON.parse(fs.readFileSync(file)).status,'sending');}finally{fs.unlinkSync(file);fs.rmdirSync(dir);}});
