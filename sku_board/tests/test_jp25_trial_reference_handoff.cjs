const assert=require('node:assert/strict');
const w=require('../static/jp25-workbench.js');
const firstFile={id:'primary-face'},secondFile={id:'scene'};
const originals=Array.from({length:11},(_,i)=>({file:{id:i},role:'layout'}));
originals[5]={file:firstFile,role:'person'};
originals[10]={file:secondFile,role:'scene'};
const source={id:'source',referenceImages:originals,jp25Workbench:{referenceMode:'textDesign'}};
const page={page:24,jp25ReferenceMode:'textDesign',jp25SemanticStatus:'pass',
 modelPrompt:'Create a photograph. Identity from Image 6; scene from Image 11. Print 「朝の迷い」.',
 visualEnhancement:{imagePrompt:'Create a photograph.'}};
const seed=w.trialSeed(source,page,[originals[5],originals[10]]);
assert.ok(seed.prompt.includes('[REFERENCE MAP] Image 1=person; Image 2=scene'));
assert.ok(seed.prompt.includes('Identity from Image 1; scene from Image 2.'));
assert.ok(seed.prompt.includes('written design controls'));
assert.ok(seed.prompt.includes('unassigned identities'));
assert.equal(seed.sourcePromptText,page.modelPrompt);
assert.equal(seed.referenceContextAdded,true);
assert.equal(seed.prompt,seed.userIntent);
assert.equal(seed.prompt,seed.compiledIntent);
assert.equal(source.referenceImages.length,11);
assert.equal(page.modelPrompt.includes('Image 6'),true);
const none=w.trialSeed(source,page,[]);
assert.equal(none.prompt,page.modelPrompt);
assert.equal(none.referenceContextAdded,false);
console.log('JP25 trial local reference map, original-body provenance and no-reference compatibility: passed');
