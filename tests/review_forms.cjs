// Drive the shipped HTML against the same request handler, including on hosts without sockets.
const assert = require("node:assert/strict");
const { JSDOM } = require("jsdom");
const fs = require("node:fs");
const {execFileSync} = require("node:child_process");

async function exercise() {
  const [python,project,session,mode]=process.argv.slice(2);
  const url = new URL("http://localhost/session/");
  const bridge = `
import json, sys
from termline.project import Project
from termline.review import Review
from termline.review_server import ReviewPage
p = ReviewPage(Review(Project(sys.argv[1]),sys.argv[2]),"localhost","session")
method, endpoint, data = json.load(sys.stdin)
print(json.dumps(p.dispatch(method,p.prefix+endpoint,p.address,p.origin,data)))
`;
  const requests = [];
  let firstRenderMs, dataReady, pauseNext, resumeRequest;
  const dom = new JSDOM(fs.readFileSync("termline/review.html","utf8"), {
    runScripts: "dangerously", url:url.href,
    beforeParse(window) {
      window.HTMLElement.prototype.scrollIntoView = () => {};
      if(mode==="scale"){
        const observer=new window.MutationObserver(()=>{
          if(window.document.getElementById("automatic")?.firstElementChild){
            firstRenderMs=performance.now()-dataReady;
            observer.disconnect();
          }
        });
        observer.observe(window.document,{childList:true,subtree:true});
      }
      window.fetch = async (path, options) => {
        const body = options.body && JSON.parse(options.body);
        requests.push({ path, body });
        if(path===pauseNext){
          pauseNext=null;
          const error=await new Promise(resolve=>resumeRequest=resolve);
          resumeRequest=null;
          if(error) return {ok:false,json:async()=>({error})};
        }
        const [code,result]=JSON.parse(execFileSync(python,["-c",bridge,project,session],{
          input:JSON.stringify([options.method||"GET",path,body]),encoding:"utf8",maxBuffer:16*1024*1024
        }));
        if(path==="state") dataReady=performance.now();
        return {ok:code===200,json:async()=>result};
      };
    },
  });
  try {
    const { document, Event } = dom.window;
    async function until(condition) {
      const deadline = Date.now() + 5000;
      while (!condition()) {
        if (Date.now() > deadline) throw new Error("Page did not update: " + document.getElementById("notice").textContent);
        await new Promise(resolve => setTimeout(resolve, 10));
      }
    }
    if(mode==="scale"){
      await until(()=>document.getElementById("automatic").textContent.includes("300 renamed automatically"));
      assert.equal(document.querySelectorAll(".evidence-row").length,0);
      console.log("Initial jsdom render from decoded state:",firstRenderMs.toFixed(1),"ms");
      const outer=document.querySelector("#automatic details");
      outer.open=true;outer.querySelector("details").open=true;
      await until(()=>document.querySelector(".evidence-row"));
      assert.equal(document.querySelectorAll(".evidence-row").length,20);
      const more=[...outer.querySelectorAll("button")].find(b=>b.textContent==="Show more");
      more.click();assert.equal(document.querySelectorAll(".evidence-row").length,40);
      return;
    }
    await until(() => document.querySelector("article"));
    const cards = [...document.querySelectorAll("article")];
    const button = (card, label) => [...card.querySelectorAll("button")].find(b => b.textContent === label);
    const details=(root,label)=>[...root.querySelectorAll("details")].find(d=>d.firstChild.textContent.includes(label));
    if(mode==="save-feedback"){
      const card=cards[0], [english,korean]=card.querySelectorAll("fieldset");
      const own=group=>[...group.querySelectorAll("label")].find(l=>l.textContent==="Write my own");
      const field=group=>group.querySelector('input[type="text"]');
      const set=(control,value)=>{control.value=value;control.dispatchEvent(new Event("input"));};
      const error=group=>group.querySelector(".field-error");
      const finish=document.getElementById("finish"), notice=document.getElementById("notice");
      const originalFinish=finish.textContent;
      for(const note of card.querySelectorAll(".name-note")){
        if(!note.textContent) continue;
        assert.equal(dom.window.getComputedStyle(note).display,"block");
        assert.ok(!note.textContent.includes(".”."));
      }
      const notes=[...card.querySelectorAll(":scope > .name-note")];
      assert.equal(notes.length,2);
      assert.match(notes[0].textContent,/evaluation batch already exists.*one evaluation run\.$/);
      assert.match(notes[1].textContent,/평가 묶음 already exists.*one evaluation run\.$/);
      assert.equal(dom.window.getComputedStyle(error(english)).display,"none");

      // Missing choices and whitespace both get a visible error without a request or rerender.
      own(english).click();set(field(english),"   ");
      button(card,"Save standard names").click();
      assert.equal(requests.length,1);
      assert.equal(document.activeElement,field(english));
      assert.equal(error(english).textContent,"Enter a standard name for English.");
      assert.equal(error(korean).textContent,"Choose a standard name for Korean or write your own.");
      assert.equal(error(english).hidden,false);
      assert.equal(error(english).getAttribute("role"),"alert");
      assert.equal(field(english).getAttribute("aria-describedby"),error(english).id);
      assert.equal(field(english).getAttribute("aria-invalid"),"true");
      set(field(english),"disease recall");
      assert.equal(error(english).hidden,true);
      button(card,"Save standard names").click();
      assert.equal(document.activeElement,korean.querySelector('input[type="radio"]'));
      assert.equal(field(english).value,"disease recall");
      own(korean).click();set(field(korean),"");
      button(card,"Save standard names").click();
      assert.equal(error(korean).textContent,"Enter a standard name for Korean.");
      assert.equal(requests.length,1);
      set(field(korean),"질병 재현율");
      assert.equal(error(korean).hidden,true);
      assert.equal(field(korean).hasAttribute("aria-invalid"),false);

      // Delay a save: Finish cannot race it, and a server error preserves every entered value.
      pauseNext="decision";
      button(card,"Save standard names").click();
      await until(()=>resumeRequest);
      assert.equal(finish.disabled,true);
      assert.equal(finish.textContent,"Saving…");
      assert.equal(notice.textContent,"Saving…");
      assert.equal(document.querySelector("main").getAttribute("aria-busy"),"true");
      assert.equal(field(english).disabled,true);
      finish.click();
      assert.deepEqual(requests.map(r=>r.path),["state","decision"]);
      resumeRequest("The save failed. Try again.");
      await until(()=>notice.textContent==="The save failed. Try again.");
      assert.equal(finish.disabled,false);
      assert.equal(finish.textContent,originalFinish);
      assert.equal(document.querySelector("main").hasAttribute("aria-busy"),false);
      assert.equal(document.querySelector("article"),card);
      assert.equal(field(english).value,"disease recall");
      assert.equal(field(korean).value,"질병 재현율");
      assert.equal(field(english).disabled,false);
      assert.equal(document.getElementById("approve-new").disabled,true);

      pauseNext="decision";
      button(card,"Save standard names").click();
      await until(()=>resumeRequest);
      resumeRequest();
      await until(()=>document.querySelector(".saved"));
      assert.equal(finish.disabled,false);
      assert.equal(finish.textContent,originalFinish);
      assert.deepEqual(requests.at(-1).body.values,{en:"disease recall",ko:"질병 재현율"});
      assert.equal(document.getElementById("accept").disabled,true);
      button(document,"Edit decision").click();
      await until(()=>!document.querySelector(".saved"));

      // Finish recovers from an error and remains disabled after a successful finish.
      pauseNext="finish";finish.click();
      await until(()=>resumeRequest);
      assert.equal(finish.disabled,true);
      assert.equal(notice.textContent,"Finishing review…");
      resumeRequest("Could not finish. Try again.");
      await until(()=>notice.textContent==="Could not finish. Try again.");
      assert.equal(finish.disabled,false);
      assert.equal(finish.textContent,originalFinish);
      finish.click();
      await until(()=>notice.textContent.includes("Return to chat"));
      assert.equal(finish.disabled,true);
      assert.ok([...document.querySelectorAll("button")].every(b=>b.disabled));
      assert.ok([...document.querySelectorAll("input,select,textarea")].every(c=>c.id==="withhold" ? !c.disabled : c.disabled));
      assert.equal(document.getElementById("withhold").disabled,false);
      assert.equal(document.querySelector("main").hasAttribute("aria-busy"),false);
      assert.equal(requests.filter(r=>r.path==="finish").length,2);
      return;
    }
    if(mode==="capital"){
      // A sentence-initial card previews the applied capital, for the suggestion and for typed wording.
      const card=cards[0], after=()=>card.querySelector(".grid section:nth-child(2) mark.added").textContent;
      assert.equal(after(),"Scoring guide");
      const field=card.querySelector("form input");
      field.value="score rubric";field.dispatchEvent(new Event("input"));
      assert.equal(after(),"Score rubric");
      field.value="iOS guide";field.dispatchEvent(new Event("input"));
      assert.equal(after(),"iOS guide");
      field.value="non-ASCII guide";field.dispatchEvent(new Event("input"));
      assert.equal(after(),"Non-ASCII guide");
      const renames=details(document,"renamed automatically");renames.open=true;
      await until(()=>renames.querySelector("mark.added"));
      assert.deepEqual([...renames.querySelectorAll("mark.added")].map(m=>m.textContent).sort(),
                       ["Evaluation batch","evaluation batch","scoring guide"]);
      return;
    }
    if(mode==="spelling"){
      const card=cards[0];
      assert.match(card.querySelector("h2").textContent,/Add 試験組 as an old Japanese spelling of evaluation batch/);
      assert.match(card.textContent,/3 scanned Japanese passages/);
      assert.match(card.textContent,/Prepare the \[evaluation batch\]/);
      assert.equal(card.querySelectorAll(".grid").length,3);
      button(card,"Edit text").click();
      const form=card.querySelector("form");
      assert.equal(form.hidden,false);
      form.querySelector("input").value="   ";
      form.dispatchEvent(new Event("submit",{cancelable:true}));
      assert.equal(form.querySelector(".field-error").textContent,"Enter a spelling.");
      assert.equal(requests.length,1);
      form.querySelector("input").value="試験";
      form.dispatchEvent(new Event("submit",{cancelable:true}));
      await until(()=>button(document,"Edit decision"));
      assert.match(document.querySelector("article").textContent,/Saved: added 試験 as an old spelling/);
      button(document,"Edit decision").click();
      await until(()=>button(document,"Reject"));
      button(document,"Reject").click();
      await until(()=>document.querySelector("article").textContent.includes("Saved: rejected"));
      return;
    }
    if(mode==="apply"){
      assert.equal(document.querySelector('#stages [aria-current="step"]').textContent,"2 · Review documents");
      const ownCard=cards[0];
      button(ownCard,"Write my own").click();
      const ownForm=ownCard.querySelector("form"), ownField=ownForm.querySelector("input");
      ownField.value="   ";ownField.dispatchEvent(new Event("input"));
      ownForm.dispatchEvent(new Event("submit",{cancelable:true}));
      assert.equal(ownCard.querySelector(".field-error").textContent,"Enter replacement wording.");
      assert.equal(ownCard.querySelector(".field-error").hidden,false);
      assert.equal(document.activeElement,ownField);
      assert.deepEqual(requests.map(r=>r.path),["state"]);
      const control=document.getElementById("withhold");
      control.click();
      assert.match(document.getElementById("verdict-totals").textContent,/renamed automatically 3 → 1.*needs a person 2 → 4/);
      assert.ok(details(document.getElementById("comparison"),"4 need a person"));
      assert.deepEqual(requests.map(r=>r.path),["state"]);
      control.click();
      const renames=details(document,"renamed automatically");renames.open=true;
      const translated=details(renames,"Translation of a source");translated.open=true;
      await until(()=>button(translated,"Keep this one instead"));
      const why=details(translated,"Why");why.open=true;
      assert.match(why.textContent,/paired by.*evaluation batch/);
      assert.match(why.textContent,/Without this translation link: needs a person, because the translation needs source evidence/);
      assert.equal(why.querySelector("p[lang=en] mark").textContent,"evaluation batch");
      assert.ok(why.querySelector(".source-pair section:first-child mark"));
      const edit=why.closest(".evidence-row");
      const [before,after]=edit.querySelectorAll(":scope > small");
      assert.deepEqual([before.textContent,after.textContent],["Before","After"]);
      assert.equal(before.previousElementSibling.tagName,"STRONG");
      assert.equal(after.previousElementSibling,before.nextElementSibling);
      for(const label of [before,after]){
        const style=dom.window.getComputedStyle(label);
        assert.equal(style.display,"block");
        assert.equal(style.margin,dom.window.getComputedStyle(before).margin);
        assert.equal(label.nextElementSibling.tagName,"P");
      }
      assert.notEqual(edit.querySelector("mark.removed").textContent,edit.querySelector("mark.added").textContent);
      assert.equal(dom.window.getComputedStyle(edit.querySelector("mark.removed")).textDecoration,"line-through");
      assert.equal(dom.window.getComputedStyle(edit.querySelector("mark.added")).textDecoration,"underline");
      const raw=details(why,"Show graph path");raw.open=true;
      await until(()=>raw.textContent.includes("TRANSLATION_OF"));
      assert.ok(renames.querySelector(".evidence-row mark"));
      button(translated,"Keep this one instead").click();
      await until(()=>button(document,"Edit decision"));
      control.click();
      assert.match(document.getElementById("verdict-totals").textContent,/renamed automatically 2 → 1.*kept 6 → 6.*needs a person 2 → 3/);
      control.click();
      button(document,"Edit decision").click();
      await until(()=>!button(document,"Edit decision"));
      button(document.querySelector("#cards article"),"Decide later").click();
      assert.equal(document.activeElement,document.querySelectorAll("#cards article")[1]);
      button(document,"Finish document review").click();
      await until(()=>document.getElementById("notice").textContent.includes("left for later"));
      // Apply is not a command: undecided places return in the next review, and documents
      // change only after the person confirms the preview in chat.
      assert.equal(document.getElementById("notice").textContent,
        "0 decided, 2 left for later. Documents change only when you confirm the preview in chat. "
        +"Run review again to see the rest. Return to chat to inspect and approve the exact diff.");
      assert.equal(document.querySelector('#stages [aria-current="step"]').textContent,"3 · Approve the diff");
      assert.deepEqual(requests.map(r=>r.path),["state","evidence","decision","undo","finish"]);
      assert.equal(control.disabled,false);
      control.click();
      assert.equal(control.checked,true);
      assert.equal(document.getElementById("comparison").hidden,false);
      assert.match(document.getElementById("verdict-totals").textContent,/renamed automatically 3 → 1.*needs a person 2 → 4/);
      control.click();
      assert.equal(document.getElementById("finish").disabled,true);
      const keptAfterFinish=details(document,"renamed automatically");keptAfterFinish.open=true;
      const otherGroup=[...keptAfterFinish.querySelectorAll("details")].find(d=>!d.open);
      if(otherGroup){otherGroup.open=true;assert.ok([...otherGroup.querySelectorAll("button")].every(b=>b.disabled));}
      assert.deepEqual(requests.map(r=>r.path),["state","evidence","decision","undo","finish"]);
      return;
    }
    if(mode==="proposals"){
      for(const c of cards){
        assert.match(c.textContent,/Another proposal uses the same name/);
        assert.ok(c.querySelector("small[title^=Similarity]"));
        assert.ok(!c.textContent.includes("proposal-"));
      }
      const merge=cards[0].querySelector('[data-key="b"]'), name=merge.textContent.split("another name for ")[1];
      assert.ok(name);
      merge.click();
      await until(()=>document.querySelector(".saved"));
      assert.ok(document.querySelector(".saved").textContent.endsWith("another name for "+name));
      return;
    }
    const meanings = cards.find(c => c.querySelector("h2").textContent.includes("different meanings"));
    button(meanings, "B · Two concepts").click();
    const names = [...meanings.querySelectorAll("label input:not([type])")];
    assert.deepEqual(names.map(n => n.value), ["evaluation batch", "alert display"]);
    const definition = "A set of examples scored together in one evaluation run.";
    assert.ok(names[0].parentElement.nextElementSibling.textContent.includes(definition));
    names[1].value = "   ";
    names[1].dispatchEvent(new Event("input"));
    button(meanings, "Save both names").click();
    assert.equal(meanings.querySelector(".field-error:not([hidden])").textContent, "Enter a name for the second meaning.");
    assert.equal(document.activeElement, names[1]);
    assert.equal(requests.length, 1);
    names[1].value = "alert preview";
    names[1].dispatchEvent(new Event("input"));
    assert.equal(names[1].parentElement.nextElementSibling.textContent, "");

    const variants = cards.find(c => c.querySelector("h2").textContent.includes("several names"));
    assert.match(document.getElementById("scope").textContent,/Read .* documents: English .*Korean .*Skipped/);
    const sample=details(variants,"hit rate · 2 places");sample.open=true;
    assert.match(sample.textContent,/Hit rate is reported daily/);
    assert.match(sample.textContent,/docs\/en\/metrics.md · line 1/);
    const [english, korean] = variants.querySelectorAll("fieldset");
    assert.equal(variants.querySelector(":checked"), null);
    const own = english.querySelector('input[type="text"]');
    assert.ok(own.hidden);
    [...english.querySelectorAll("label")].find(l => l.textContent === "Write my own").click();
    assert.equal(own.hidden, false);
    assert.equal(own.value, "evaluation batch");
    assert.ok(english.textContent.includes(definition));
    assert.equal(korean.querySelector('input[type="text"]').value, "");
    own.value = "eval batch";
    own.dispatchEvent(new Event("input"));
    assert.ok(english.textContent.includes("eval batch already exists"));
    own.value = "STRASSE";
    own.dispatchEvent(new Event("input"));
    assert.ok(english.textContent.includes(definition));
    assert.deepEqual(requests.map(r => r.path), ["state"]);

    assert.equal(document.getElementById("ask-name").hidden, false);
    button(meanings, "Save both names").click();
    assert.equal(document.activeElement.id, "person");
    assert.equal(requests.length, 1);
    document.getElementById("person").value = "Page Reviewer";
    button(meanings, "Save both names").click();
    await until(() => document.querySelector(".saved"));
    assert.deepEqual(requests.slice(1).map(r => r.path), ["reviewer", "decision"]);
    assert.deepEqual(requests.at(-1).body.values.names, ["evaluation batch", "alert preview"]);
    assert.equal(document.getElementById("ask-name").hidden, true);
    assert.ok(document.getElementById("reviewer").textContent.includes("Page Reviewer"));
    button(document, "Edit decision").click();
    await until(() => !document.querySelector(".saved"));
    assert.equal(document.getElementById("ask-name").hidden, true);
  } finally {
    dom.window.close();
  }
}
exercise().catch(error => { console.error(error); process.exitCode = 1; });
