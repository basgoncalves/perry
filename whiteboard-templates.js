/* Ready-made presentations for Perry Whiteboard.
   {n: name, d: what it is for, th: theme number, arr: '' | 'orbit' | 'journey' | 'spiral', s: slides}
   picture = [file in templates/, width, height]; pic takes the place of the layout's coloured
   picture box, or the area x,y,w,h added after its height.
   g = heading in the picker, when it isn't the show style.
   slide = [layout, [texts, in the layout's order], {tr, build, order, img: [[picture,x,y,w,h]], pic: picture}] on a 1280 x 720 slide. */
window.PerryTemplates=[
{g:'Your projects',n:'BioScout Web',d:'Ready to present: what it does, how it works, how far to trust it',th:10,arr:'orbit',s:[
 ['title',['BioScout Web','Movement tracking and musculoskeletal modelling in a web page'],{img:[[['bioscout/logo.png',256,256],560,50,160,160]]}],
 ['two',['Why it exists','What usually needs a lab PC\n- Turning a filmed movement into joint angles and loads\n- Taking motion capture through OpenSim to muscle and joint forces','What BioScout Web does\n- Both, in the browser\n- Nothing to install, no server\n- Works offline after the first load'],{build:1}],
 ['picture',['Start here','Pick what you need:\n\n- Record\n- Process\n- Simulate\n- Visualise\n- Analysis\n- Physics playground',''],{pic:['bioscout/home.png',1200,538,560,130,680,460]}],
 ['timeline',['From a phone video to joint loads','Film','Track','Angles','Loads','Side on, about 3 m away, phone propped up','33 body landmarks per frame','Joint angles, reps and range of motion','Joint moments, and estimated muscle and contact forces'],{order:[0,1,5,2,6,3,7,4,8],build:1}],
 ['picture',['Record','- Film live, or use a video you have\n- Set height and body mass first\n- Live feedback while you move\n- Export files for OpenSim',''],{pic:['bioscout/record.jpg',1200,643,560,130,680,460]}],
 ['cards',['For the lab','Process: open force plate, EMG and motion capture files, then filter and plot','Simulate: from a .c3d to muscle and joint forces, no OpenSim install','Analyse: reliability, t-tests, ANOVA, regression and SPM']],
 ['content',['Checked against OpenSim on the same data','- Inverse kinematics: joint angles within 0.015°\n- Muscle lengths: about 0.5 mm; moment arms: about 1 mm (median)\n- Static optimisation: soleus 1607 N against 1603 N\n- Joint reactions: ankle about 2 %, vertical hip and knee within about 10 %\nThese are for the lab pipeline (Simulate), not for phone video.']],
 ['two',['How far to trust phone video','Reliable\n- Rep count\n- Joint angles and range of motion\n- Squat depth and pull-up travel','Estimates only\n- Muscle and joint contact forces: trust the ranking more than the newtons\n- It cannot see added weight\n- One camera: no out-of-plane motion\n- Not a medical device'],{build:1}],
 ['big',['0','videos uploaded for analysis. It all runs on your own device, and only body landmarks are kept']],
 ['picture',['Try it','basgoncalves.github.io/bioscout-web\n\nOpen it in the browser, or add it to your home screen.\n\nDr. Basílio Gonçalves',''],{pic:['bioscout/qr.png',500,500]}]]},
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
