import {readFile} from 'node:fs/promises';
import assert from 'node:assert/strict';
import {loadData} from '../../website/scripts/data.mjs';
const source='be-fulbright-belgium-luxembourg';
export async function validateNative(root){
 const records=JSON.parse(await readFile(root+'/'+source+'/data.json','utf8'));
 const metadata=JSON.parse(await readFile(root+'/'+source+'/metadata.json','utf8'));
 assert.equal(metadata.source,source);
 assert(records.every(record=>record.source===source));
 const data=await loadData(root);
 assert.deepEqual(data.opportunities.map(x=>x.id).sort(),records.map(x=>x.id).sort());
 return records.length;
}
if(process.argv.includes('--readiness')){
 for(const name of ['positive','empty']) await validateNative('/dev/shm/belgium539/readiness/'+name);
 await assert.rejects(()=>validateNative('/dev/shm/belgium539/readiness/wrong-source'));
 console.log('Synthetic readiness passed actual consumer wrapper, exact IDs, valid empty and wrong-source rejection.');
}
if(process.argv.includes('--native')){
 const counts={};
 for(const name of ['raw','current','empty'])counts[name]=await validateNative('/dev/shm/belgium539/native/'+name);
 console.log(JSON.stringify({actual_native_consumer_counts:counts}));
}
