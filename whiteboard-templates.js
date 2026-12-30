/* Ready-made presentations for Perry Whiteboard.
   {n: name, d: what it is for, th: theme number, arr: '' | 'orbit' | 'journey' | 'spiral', s: slides}
   slide = [layout, [texts, in the layout's order], {tr, build, add: [[shape,x,y,w,h,accent,text]]}] on a 1280 x 720 slide. */
window.PerryTemplates=[
{n:'Research talk',d:'Conference talk: question, methods, results, take-home',th:1,arr:'',s:[
 ['title',['Your study in one clear sentence','Your name  ·  Institution  ·  Conference']],
 ['content',['Why it matters','- The problem, and who it affects\n- What we already know\n- What is still missing\nOur question: write it here as one sentence'],{build:1}],
 ['timeline',['How we did it','Recruit','Measure','Model','Analyse','Who took part','What you recorded','How you modelled it','Which comparison'],{tr:'push',order:[0,1,5,2,6,3,7,4,8]}],
 ['picture',['Main result','The finding in one sentence.\n\n- What the figure shows\n- How large the effect is\n- How sure we are','Your main figure here']],
 ['big',['00 %','Replace with the one number people should remember']],
 ['two',['What it means','What this adds\n- First point\n- Second point','Limits\n- First limit\n- Second limit']],
 ['cards',['Take home','What we asked','What we found','What to do next'],{build:1}],
 ['section',['?','Thank you. Questions?']]]},
{n:'Lecture',d:'Teaching: goals, concept, example, exercise, recap',th:7,arr:'',s:[
 ['title',['Lecture title','Course  ·  Week 1']],
 ['cards',['After today you can…','Explain the main idea','Apply it to an example','Spot common mistakes'],{build:1}],
 ['section',['1','The main idea']],
 ['two',['The concept','In words\n- Definition\n- When it applies\n- When it does not','In a picture\nDraw it here with the pen while you explain'],{tr:'push'}],
 ['timeline',['Worked example','Given','Set up','Solve','Check','What we know','What we draw','What we compute','Does it make sense?'],{order:[0,1,5,2,6,3,7,4,8],build:1}],
 ['section',['2','Your turn']],
 ['content',['Exercise (10 minutes)','- Work in pairs\n- Write down your assumptions first\n- Compare with the pair next to you']],
 ['quote',['The one sentence to remember from today','Recap']]]},
{n:'Project overview',d:'Main idea in the middle, one topic per slide around it',th:2,arr:'orbit',s:[
 ['title',['Project name','What it does, in one line']],
 ['content',['Goal','- What will be different when we are done\n- Who it is for\n- How we will know it worked']],
 ['cards',['Work packages','Build','Test','Share']],
 ['two',['People','Core team\n- Name, role\n- Name, role','Partners\n- Name, role\n- Name, role']],
 ['timeline',['Plan','Start','Pilot','Main phase','Finish','Month','Month','Month','Month'],{order:[0,1,5,2,6,3,7,4,8]}],
 ['content',['Risks','- What could go wrong\n- How we would notice early\n- What we would do']],
 ['big',['Next','The first step, who does it, and by when']]]},
{n:'Meet the team',d:'Group in the middle, fly out to each person or area',th:10,arr:'orbit',s:[
 ['title',['Our team','Who we are and what we work on']],
 ...['Person one','Person two','Person three'].map(p=>['picture',[p,'Role\n\n- Works on\n- Ask them about\n- Outside work','Photo']]),
 ['cards',['What we do','Research','Teaching','Tools']],
 ['quote',['What we care about, in our own words','The team']]]},
{n:'Study journey',d:'A path from the first question to the result',th:4,arr:'journey',s:[
 ['title',['From question to answer','The path of our study']],
 ['section',['1','The question']],
 ['content',['What made us curious','- What we noticed\n- What did not fit\n- What we decided to test']],
 ['section',['2','The work']],
 ['picture',['In the lab','- What a session looked like\n- What was harder than expected\n- What we changed','Photo of the setup']],
 ['section',['3','The answer']],
 ['big',['Yes / No','What we found, in one plain sentence']],
 ['content',['Where the path goes next','- The open question\n- Who we need\n- When we start']]]},
{n:'Product story',d:'Problem, idea, how it works, what you ask for',th:6,arr:'journey',s:[
 ['title',['Product name','The promise in one line']],
 ['quote',['The problem, as a customer would say it','A typical customer']],
 ['picture',['Our idea','- What it does\n- What makes it different\n- Why now','Picture of the product']],
 ['timeline',['How it works','Sign up','Set up','Use','Improve','First minute','First day','Every week','Over time'],{order:[0,1,5,2,6,3,7,4,8]}],
 ['cards',['What you get','Benefit one','Benefit two','Benefit three']],
 ['big',['€ 00','Price, and what is included']],
 ['content',['What we ask','- What you need from this audience\n- What they get in return\n- The next step']]]},
{n:'One big idea',d:'Spirals outwards from a single statement',th:5,arr:'spiral',s:[
 ['title',['One big idea','Say it in seven words or fewer']],
 ['quote',['The belief most people hold today','What everyone says']],
 ['big',['But…','The thing that does not fit']],
 ['two',['Two ways to see it','Before\n- How it is done now\n- What that costs','After\n- How it could be done\n- What that changes']],
 ['cards',['Three reasons','Reason one','Reason two','Reason three']],
 ['picture',['One example','Tell it as a short story:\n- Who\n- What happened\n- What changed','A picture that shows it']],
 ['section',['!','Now you try it']]]},
{n:'Year in review',d:'Highlights of the year, spiralling out to the next one',th:3,arr:'spiral',s:[
 ['title',['Our year','Year in review']],
 ['timeline',['Four moments','Winter','Spring','Summer','Autumn','What happened','What happened','What happened','What happened'],{order:[0,1,5,2,6,3,7,4,8]}],
 ['big',['00','The number we are proud of']],
 ['picture',['Best moment','What happened, and why it mattered to us','Photo of the moment']],
 ['two',['Honest look back','Went well\n- First thing\n- Second thing','Do differently\n- First thing\n- Second thing']],
 ['cards',['Next year','Start','Stop','Keep going']],
 ['quote',['Thank you for a great year','All of us']]]}];
