import assert from "node:assert/strict";
import {mkdirSync,readFileSync,writeFileSync} from "node:fs";
import {fileURLToPath} from "node:url";
import {join} from "node:path";
import {chromium} from "playwright";

const root=fileURLToPath(new URL("../../",import.meta.url));
const chapter=JSON.parse(readFileSync(join(root,"chapter.json"),"utf8"));
const base=process.env.BASE_URL??`http://127.0.0.1:${chapter.port}`;
const out=join(root,"docs/evidence"),images=join(root,"screenshots"),checks=[];
mkdirSync(out,{recursive:true});mkdirSync(images,{recursive:true});
const browser=await chromium.launch({executablePath:process.env.CHROME_PATH||undefined});
try{
  const context=await browser.newContext({viewport:{width:1440,height:1000},reducedMotion:"reduce"});
  const page=await context.newPage(),errors=[];
  page.on("pageerror",e=>errors.push(e.message));
  await page.goto(base);await page.getByRole("heading",{name:chapter.title,exact:true}).waitFor();
  await page.screenshot({path:join(images,"overview-desktop.png"),fullPage:true});
  checks.push("chapter-specific overview");
  await page.getByRole("button",{name:"Chapter lab",exact:true}).click();
  if(chapter.number===16){
    await page.getByRole("checkbox",{name:/Explicitly preview/}).check();
    await page.getByRole("button",{name:"Delegate study task",exact:true}).click();
    await page.getByRole("heading",{name:"Supervision: completed",exact:true}).waitFor();
    await page.getByText("Confirmed tool calls: 3 · Delegations: 3",{exact:true}).waitFor();
    checks.push("real supervisor and three scoped native-MCP children");
    await page.getByLabel("Delegation fixture",{exact:true}).selectOption("wrong-scope");
    await page.getByRole("button",{name:"Delegate study task",exact:true}).click();
    await page.getByText("DELEGATED_SCOPE_DENIED",{exact:true}).waitFor();
    await page.getByLabel("Delegation fixture",{exact:true}).selectOption("second-wrong-scope");
    await page.getByRole("button",{name:"Delegate study task",exact:true}).click();
    await page.getByText("Confirmed tool calls: 1 · Delegations: 2",{exact:true}).waitFor();
    await page.getByText("DELEGATED_SCOPE_DENIED",{exact:true}).waitFor();
    await page.screenshot({path:join(images,"scope-denial-desktop.png"),fullPage:true});
    await page.getByLabel("Delegation fixture",{exact:true}).selectOption("base");
    await page.getByRole("button",{name:"Delegate study task",exact:true}).click();
    await page.getByRole("heading",{name:"Supervision: completed",exact:true}).waitFor();
    checks.push("actual child scope denial stays explicit");
  }else if(chapter.number===17){
    await page.getByRole("checkbox",{name:/Explicitly preview/}).check();
    await page.getByRole("button",{name:"Create misconception board",exact:true}).click();
    await page.getByRole("heading",{name:"Board revision: 0",exact:true}).waitFor();
    await page.getByRole("button",{name:"Contribute at expected revision",exact:true}).click();
    await page.getByRole("heading",{name:"Board revision: 1",exact:true}).waitFor();
    await page.getByLabel("Board contributor",{exact:true}).selectOption("practice");
    await page.getByRole("button",{name:"Contribute at expected revision",exact:true}).click();
    await page.getByRole("heading",{name:"Board revision: 2",exact:true}).waitFor();
    checks.push("both real specialists contribute role-owned original evidence");
    await page.getByLabel("Expected board revision",{exact:true}).fill("0");
    await page.getByRole("button",{name:"Contribute at expected revision",exact:true}).click();
    await page.getByRole("alert").filter({hasText:"BOARD_REVISION_CONFLICT"}).waitFor();
    await page.screenshot({path:join(images,"revision-conflict-desktop.png"),fullPage:true});
    await page.getByRole("button",{name:"Reload current board",exact:true}).click();
    await page.getByRole("alert").waitFor({state:"detached"});
    await page.waitForFunction(()=>document.querySelector('[aria-label="Expected board revision"]')?.value==="2");
    assert.equal(await page.getByLabel("Expected board revision",{exact:true}).inputValue(),"2");
    checks.push("visible stale-write conflict and explicit reload recovery");
  }else{
    await page.getByRole("button",{name:"Compare three patterns",exact:true}).click();
    await page.getByRole("heading",{name:"Selected pattern: workflow",exact:true}).waitFor({timeout:90000});
    assert.equal(await page.locator("tbody tr").count(),24);
    assert.equal(await page.locator("tbody tr").filter({hasText:"FAIL"}).count(),0);
    checks.push("24 actual equal-contract pattern rows including adverse cases");
    const download=page.waitForEvent("download");
    await page.getByRole("button",{name:"Download measured ADR and rows",exact:true}).click();
    const saved=await download;assert.equal(saved.suggestedFilename(),"pattern-decision.json");
    checks.push("simplest-eligible ADR and full measured rows downloadable");
  }
  await page.screenshot({path:join(images,"chapter-lab-desktop.png"),fullPage:true});
  await page.setViewportSize({width:390,height:844});
  await page.evaluate(async()=>{
    await document.fonts.ready;
    await new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)));
  });
  assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth+1),false);
  if(chapter.number===18){
    assert.ok(await page.getByRole("region",{name:"Measured pattern comparison",exact:true})
      .evaluate(element=>element.scrollWidth>element.clientWidth));
  }
  await page.screenshot({path:join(images,"chapter-lab-mobile.png"),fullPage:true,animations:"disabled"});
  checks.push("390px layout without document horizontal overflow");
  await page.setViewportSize({width:1440,height:1000});
  await page.getByRole("button",{name:"Compare policies",exact:true}).click();
  await page.getByRole("button",{name:"Compare all three",exact:true}).click();
  await page.locator(".status.completed").first().waitFor();
  assert.equal(await page.locator(".status.completed").count(),3);
  checks.push("shared native-MCP baseline preserved");
  await page.getByRole("button",{name:"APIs",exact:true}).click();
  const schema=await (await fetch(`${base}/api/openapi.json`)).json();
  const count=Object.values(schema.paths).reduce((n,path)=>n+Object.keys(path).filter(
    method=>["get","post","put","patch","delete"].includes(method)).length,0);
  await page.locator(".api-list article").first().waitFor();
  assert.equal(await page.locator(".api-list article").count(),count);
  const swagger=await context.newPage();await swagger.goto(`${base}/api/docs`);
  await swagger.locator(".swagger-ui .opblock").first().waitFor();await swagger.close();
  checks.push("OpenAPI inventory matches actual endpoints and self-hosted Swagger works");
  await page.getByRole("button",{name:"Knowledge Base",exact:true}).click();
  await page.getByRole("button",{name:"Concept Preview",exact:true}).click();
  await page.locator(".flashcard").first().click();
  assert.equal(await page.locator(".flashcard").first().getAttribute("aria-pressed"),"true");
  await page.screenshot({path:join(images,"concept-preview-desktop.png"),fullPage:true});
  await page.getByRole("button",{name:"Code Explained",exact:true}).click();
  await page.getByText("chapter_features.py",{exact:true}).waitFor();
  checks.push("specific concept flashcards and source explanations");
  await page.getByRole("button",{name:"Check My Understanding",exact:true}).click();
  for(const [i,q] of chapter.questions.entries())
    await page.locator("fieldset").nth(i).getByRole("radio").nth(q.correct).check();
  await page.getByRole("button",{name:"Check my answers",exact:true}).click();
  await page.getByText(/7\s*\/\s*7.*formative practice/).waitFor();
  checks.push("seven distinct original questions graded");
  assert.deepEqual(errors,[]);
  writeFileSync(join(out,"browser.json"),JSON.stringify({status:"passed",chapter:chapter.number,
    checks,page_errors:errors},null,2)+"\n");
  console.log(JSON.stringify({status:"passed",chapter:chapter.number,checks:checks.length}));
}finally{await browser.close();}
