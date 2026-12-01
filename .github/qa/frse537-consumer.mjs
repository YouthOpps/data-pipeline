import {readFile} from 'node:fs/promises';
import assert from 'node:assert/strict';
import {loadData} from '../../website/scripts/data.mjs';
export async function validateNative(root){
 const records=JSON.parse(await readFile(root+'/pl-frse/data.json','utf8'));
 const metadata=JSON.parse(await readFile(root+'/pl-frse/metadata.json','utf8'));
 assert.equal(metadata.source,'pl-frse');
 assert(records.every(record=>record.source==='pl-frse'));
 const data=await loadData(root);
 assert.deepEqual(data.opportunities.map(x=>x.id).sort(),records.map(x=>x.id).sort());
 return records.length;
}
if(process.argv.includes('--readiness')){
 for(const name of ['positive','empty']) await validateNative('/dev/shm/frse537/readiness/'+name);
 await assert.rejects(()=>validateNative('/dev/shm/frse537/readiness/wrong_source'));
 console.log('Actual native consumer wrapper accepts correct IDs/empty envelope and rejects wrong source before consumer normalization. Synthetic readiness only.');
}
