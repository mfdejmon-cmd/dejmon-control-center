// SPDX-License-Identifier: GPL-3.0-only
// Copyright (c) 2026 Miroslav Fotyi (Dejmon)
const fs=require('fs'), vm=require('vm'), assert=require('assert');
let rule;
vm.runInNewContext(fs.readFileSync('packaging/polkit/49-dejmon-smart.rules','utf8'),{polkit:{addRule:r=>rule=r,Result:{YES:'YES'}}});
const valid={id:'cz.dejmon.controlcenter.smart-read',lookup:k=>k==='program'?'/usr/lib/dejmon-control-center/dcc-smart-read':null};
const local={active:true,local:true,isInGroup:g=>g==='sudo'};
assert.equal(rule(valid,local),'YES');
for(const a of [{...valid,id:'org.freedesktop.policykit.exec'},{...valid,lookup:()=>'/bin/sh'}]) assert.equal(rule(a,local),undefined);
for(const s of [{...local,active:false},{...local,local:false},{...local,isInGroup:()=>false}]) assert.equal(rule(valid,s),undefined);
console.log('PASS: policy grants only exact helper to active local sudo member');
