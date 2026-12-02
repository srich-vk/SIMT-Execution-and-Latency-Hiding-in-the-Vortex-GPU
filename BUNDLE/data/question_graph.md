# Question graph: what should an ideal GPU scheduler look like?

222 questions (the tree) + 149 cross-links. Link rule: answering one question changes the answer to the other.

- **NEEDS** A → B: A cannot be answered without an answer to B (139)
- **TRADEOFF** A ↔ B: the two pull against each other (8)
- **SAME** A ↔ B: same issue seen from two branches (2)

55 questions have no cross-link (19 are branch/sub-question nodes held by the tree).

## Cross-links, by the branch they start from

### 1. What is a scheduler for?

- [1.1.1] Would programs still produce correct results without one?  
  **NEEDS →** [4.1.4] How often must pieces of work wait for one another?
- [1.1.2] Would some other part of the system have to take over its job?  
  **NEEDS →** [5.5] Which choices belong to the scheduler, and which to the compiler, programmer, or memory system?
- [1.1.4] Would the problem appear with a single program running alone, or only when several compete?  
  **NEEDS →** [8.2.3] What changes when many users share one chip instead of one owning it?
- [1.1.5] Is the problem different on a GPU than on an ordinary processor?  
  **NEEDS →** [5.2.1] Must every thread in a group run the same instruction at the same time?
- [1.2.1] Which resource on the chip is scarcest?  
  **NEEDS →** [4.5.1] Do different workloads strain different parts of the chip?
- [1.2.2] What is lost when that resource sits idle?  
  **NEEDS →** [2.3] Per unit time, per unit energy, or per unit silicon?
- [1.2.5] Are the compute units the only thing worth keeping busy?  
  **NEEDS →** [1.3.3] Does moving data count as useful work?
- [1.3.2] Is a group doing useful work when only some of its threads are active?  
  **NEEDS →** [5.2.1] Must every thread in a group run the same instruction at the same time?
- [1.3.5] Who gets to define what counts as useful?  
  **SAME ↔** [2.1] Whose goal is it: the user's, the designer's, the operator's?

### 2. Ideal by what measure?

- [2.1.1] Do these parties ever want conflicting things?  
  **NEEDS →** [2.2.1] Does speeding up the total ever slow down the single task?
- [2.1.5] Should one user's work be able to slow down another's?  
  **TRADEOFF ↔** [2.2] Finish one task fast, or finish many tasks in total?
- [2.2.1] Does speeding up the total ever slow down the single task?  
  **NEEDS →** [4.1.5] Is the work large enough to fill the whole chip?
- [2.2.1] Does speeding up the total ever slow down the single task?  
  **NEEDS →** [4.5.1] Do different workloads strain different parts of the chip?
- [2.2.5] What does a fair share mean when tasks differ in size?  
  **NEEDS →** [4.5.1] Do different workloads strain different parts of the chip?
- [2.3.3] Does heat deserve a measure of its own, apart from energy?  
  **NEEDS →** [5.1.3] What does it choose among when placing work across all the cores of the chip?
- [2.4.3] Who sets the threshold for each constraint?  
  **NEEDS →** [2.1.2] When their goals conflict, who settles the conflict?
- [2.4.5] Does the split between objective and constraints stay fixed while a program runs?  
  **NEEDS →** [8.2.4] Is a context fixed for the life of a device, or can it change while the device runs?
- [2.5.1] Do any of the measures naturally move together?  
  **NEEDS →** [2.3.1] How does doing work faster change the energy it costs?
- [2.5.2] Where two measures pull apart, how should they be weighed against each other?  
  **NEEDS →** [2.1.2] When their goals conflict, who settles the conflict?
- [2.5.2] Where two measures pull apart, how should they be weighed against each other?  
  **NEEDS →** [2.3.5] Can time, energy, and silicon all be converted into money?

### 3. Ideal under what limits?

- [3.1] What does the scheduler itself cost?  
  **NEEDS →** [6.3] What does it cost to get the missing information?
- [3.1.1] How much of the chip's area does the scheduling machinery take up?  
  **NEEDS →** [5.2] What is the finest unit the scheduler can choose to run?
- [3.1.3] Does scheduling add delay to the work it schedules?  
  **NEEDS →** [4.1.1] Is there enough independent work to cover the time each operation takes?
- [3.1.5] How much does it add to the price of making the chip?  
  **NEEDS →** [3.4.1] How does design effort grow as the scheduler grows more complex?
- [3.1.6] How does its cost grow as the chip grows?  
  **NEEDS →** [5.4.4] Should interacting choices be made jointly or one at a time?
- [3.1.6] How does its cost grow as the chip grows?  
  **NEEDS →** [6.3.3] What does it cost to carry information to the place where the decision is made?
- [3.2.1] Could the same area be spent on more compute units instead?  
  **NEEDS →** [1.2.1] Which resource on the chip is scarcest?
- [3.2.1] Could the same area be spent on more compute units instead?  
  **NEEDS →** [4.1.5] Is the work large enough to fill the whole chip?
- [3.2.2] Could the same area hold more storage close to the compute units?  
  **NEEDS →** [4.1.6] Do pieces of work compete for the same storage near the compute units?
- [3.2.2] Could the same area hold more storage close to the compute units?  
  **NEEDS →** [4.2.2] Is data reuse fixed by the program, or does it depend on the order work runs?
- [3.2.3] Could the same energy let the compute units run faster?  
  **NEEDS →** [2.3.1] How does doing work faster change the energy it costs?
- [3.2.3] Could the same energy let the compute units run faster?  
  **NEEDS →** [2.3.2] Is the measure total energy spent, or power drawn at any one moment?
- [3.2.5] What balance between scheduling machinery and compute units does the work call for?  
  **NEEDS →** [4.1.1] Is there enough independent work to cover the time each operation takes?
- [3.2.5] What balance between scheduling machinery and compute units does the work call for?  
  **NEEDS →** [4.4] Is the work known ahead of time, or discovered only at run time?
- [3.2.7] Does the right mix of unit types change between edge and cloud chips?  
  **NEEDS →** [2.3.6] Does the right unit change with where the chip will be used?
- [3.3] When is a smarter scheduler worth less than more hardware?  
  **NEEDS →** [7.4] When does improving the scheduler stop mattering?
- [3.3] When is a smarter scheduler worth less than more hardware?  
  **NEEDS →** [8.4.5] How much does each step beyond the simplest scheduler gain?
- [3.3.1] On what common scale can a smarter scheduler and extra hardware be compared?  
  **NEEDS →** [2.3.5] Can time, energy, and silicon all be converted into money?
- [3.3.1] On what common scale can a smarter scheduler and extra hardware be compared?  
  **SAME ↔** [7.1.3] Should schedulers be compared on the same hardware resources or on the same cost budget?
- [3.3.2] Can smarter scheduling do anything extra hardware cannot?  
  **NEEDS →** [4.2] Which of those can the scheduler shape, and which can it only react to?
- [3.3.3] Does extra hardware create new scheduling problems of its own?  
  **NEEDS →** [4.1.5] Is the work large enough to fill the whole chip?
- [3.3.5] Does the answer change when energy, rather than area, is the scarce budget?  
  **NEEDS →** [3.1.2] How much energy does each scheduling step spend?
- [3.4.1] How does design effort grow as the scheduler grows more complex?  
  **TRADEOFF ↔** [8.4.5] How much does each step beyond the simplest scheduler gain?
- [3.4.2] How hard is it to show that the scheduler always behaves correctly?  
  **NEEDS →** [1.1.1] Would programs still produce correct results without one?
- [3.4.3] Does a programmer need to understand the scheduler to write fast code?  
  **NEEDS →** [4.2.2] Is data reuse fixed by the program, or does it depend on the order work runs?
- [3.4.4] How much of the scheduler's behaviour should a programmer be able to see?  
  **NEEDS →** [5.5.3] Which choices should be left to the programmer?
- [3.4.5] How does the scheduler's predictability affect those who test and debug programs?  
  **TRADEOFF ↔** [8.3.5] Which choices should adapt, and which should be fixed in advance?
- [3.4.6] Does making the scheduler simpler to build shift effort onto the programmer?  
  **NEEDS →** [7.4.5] How much does a better scheduler matter once the compiler or programmer has already arranged the work carefully?

### 4. Ideal against what work?

- [4.1.1] Is there enough independent work to cover the time each operation takes?  
  **NEEDS →** [5.1.2] Is deciding how many groups run at once one of its choices?
- [4.1.2] Do threads that run together follow the same path through the program?  
  **NEEDS →** [4.2.3] Can the scheduler influence whether threads in a group take different paths?
- [4.1.3] Do threads that run together touch data that lies close together?  
  **TRADEOFF ↔** [4.2.3] Can the scheduler influence whether threads in a group take different paths?
- [4.1.6] Do pieces of work compete for the same storage near the compute units?  
  **NEEDS →** [5.1.2] Is deciding how many groups run at once one of its choices?
- [4.2] Which of those can the scheduler shape, and which can it only react to?  
  **NEEDS →** [5.1] What does it choose among?
- [4.2.1] Is the amount of available parallel work a property of the program, or of how the program is run?  
  **NEEDS →** [5.1.2] Is deciding how many groups run at once one of its choices?
- [4.2.3] Can the scheduler influence whether threads in a group take different paths?  
  **NEEDS →** [5.2.3] When threads in a group split onto different paths, does the unit of choice split with them?
- [4.2.4] What does reacting cost compared with shaping in advance?  
  **NEEDS →** [4.3.2] How abruptly does the work move from one phase to the next?
- [4.2.4] What does reacting cost compared with shaping in advance?  
  **NEEDS →** [4.4.5] Is the same work run many times, or only once?
- [4.2.4] What does reacting cost compared with shaping in advance?  
  **NEEDS →** [6.3] What does it cost to get the missing information?
- [4.2.4] What does reacting cost compared with shaping in advance?  
  **NEEDS →** [8.3.2] What does the ability to adapt cost?
- [4.3.3] Does the amount of available parallel work grow and shrink over a program's life?  
  **NEEDS →** [4.4.1] Does the work create new work as it runs?

### 5. What can a scheduler actually decide?

- [5.1.5] Is waiting, rather than issuing anything, one of its options?  
  **NEEDS →** [1.2.2] What is lost when that resource sits idle?
- [5.1.5] Is waiting, rather than issuing anything, one of its options?  
  **NEEDS →** [2.3.1] How does doing work faster change the energy it costs?
- [5.3.2] Which choices are made only when work arrives or finishes?  
  **NEEDS →** [2.2.2] How long is too long to wait for one task?
- [5.3.3] Which choices are made once for a whole program?  
  **NEEDS →** [4.3.1] Does a program pass through distinct phases with different needs?
- [5.3.4] How much deliberation can fit inside the time available for each choice?  
  **TRADEOFF ↔** [3.1.3] Does scheduling add delay to the work it schedules?
- [5.3.5] How long does a choice stay valid before the conditions behind it change?  
  **NEEDS →** [4.3.2] How abruptly does the work move from one phase to the next?
- [5.4.1] How do the scheduler's choices shape the traffic the memory system must carry?  
  **NEEDS →** [4.2.2] Is data reuse fixed by the program, or does it depend on the order work runs?
- [5.4.4] Should interacting choices be made jointly or one at a time?  
  **NEEDS →** [6.3.3] What does it cost to carry information to the place where the decision is made?
- [5.4.4] Should interacting choices be made jointly or one at a time?  
  **NEEDS →** [8.1.2] Can there be an ideal for one level of scheduling apart from the others?
- [5.5] Which choices belong to the scheduler, and which to the compiler, programmer, or memory system?  
  **NEEDS →** [6.4.5] Should the party that knows also be the party that decides?
- [5.5.1] Which choices can only be made while the program is running?  
  **NEEDS →** [4.4] Is the work known ahead of time, or discovered only at run time?
- [5.5.1] Which choices can only be made while the program is running?  
  **NEEDS →** [6.4.1] What can the hardware see that the compiler cannot?
- [5.5.2] Which choices could the compiler make instead?  
  **NEEDS →** [6.4.2] What can the compiler see that the hardware cannot?
- [5.5.3] Which choices should be left to the programmer?  
  **TRADEOFF ↔** [3.4.3] Does a programmer need to understand the scheduler to write fast code?
- [5.5.3] Which choices should be left to the programmer?  
  **NEEDS →** [6.4.3] Is there anything the programmer knows that neither the compiler nor the hardware can discover?
- [5.5.4] What role does runtime software play in these choices?  
  **NEEDS →** [6.4.4] Is there anything runtime software can observe that neither the compiler nor the hardware can?
- [5.5.5] When the compiler and the hardware both shape the same choice, whose decision prevails?  
  **NEEDS →** [6.4.6] How far should the scheduler trust information supplied by others?

### 6. What does the scheduler know?

- [6.1.5] What does it know about work that has not yet arrived?  
  **NEEDS →** [4.4.1] Does the work create new work as it runs?
- [6.1.5] What does it know about work that has not yet arrived?  
  **NEEDS →** [4.4.4] Does work arrive in a steady stream, or in unpredictable bursts?
- [6.1.6] How old is its information by the time it is used?  
  **TRADEOFF ↔** [6.3.4] How does that cost grow as the information must be more precise or more current?
- [6.2] What information would it need to decide well?  
  **NEEDS →** [2.4] Which measure is the objective, and which are only constraints?
- [6.2.1] What would it need to know about how long each group of threads will run?  
  **NEEDS →** [2.2.4] Do some tasks come with deadlines that others lack?
- [6.2.2] What would it need to know about which data each group will touch next?  
  **NEEDS →** [4.2.2] Is data reuse fixed by the program, or does it depend on the order work runs?
- [6.2.3] How far ahead would it need to see?  
  **NEEDS →** [4.1.1] Is there enough independent work to cover the time each operation takes?
- [6.2.3] How far ahead would it need to see?  
  **NEEDS →** [5.3.5] How long does a choice stay valid before the conditions behind it change?
- [6.2.4] Which missing piece of information would change its decisions the most?  
  **NEEDS →** [4.1] What properties of the work make scheduling hard?
- [6.2.5] Is there information that would not change its decisions at all?  
  **NEEDS →** [5.1] What does it choose among?
- [6.3.2] What does it cost to have the compiler or programmer supply information in advance?  
  **NEEDS →** [4.4.5] Is the same work run many times, or only once?
- [6.3.6] Is there a point at which knowing more is no longer worth what it costs?  
  **NEEDS →** [6.2.4] Which missing piece of information would change its decisions the most?
- [6.3.6] Is there a point at which knowing more is no longer worth what it costs?  
  **NEEDS →** [8.4.5] How much does each step beyond the simplest scheduler gain?
- [6.4.1] What can the hardware see that the compiler cannot?  
  **NEEDS →** [4.3.4] Can the data a program meets partway through change how it behaves?
- [6.4.1] What can the hardware see that the compiler cannot?  
  **NEEDS →** [4.3.5] Does a program's character change when other programs share the chip with it?
- [6.4.2] What can the compiler see that the hardware cannot?  
  **NEEDS →** [4.4] Is the work known ahead of time, or discovered only at run time?
- [6.4.3] Is there anything the programmer knows that neither the compiler nor the hardware can discover?  
  **NEEDS →** [1.3.5] Who gets to define what counts as useful?
- [6.4.4] Is there anything runtime software can observe that neither the compiler nor the hardware can?  
  **NEEDS →** [4.4.5] Is the same work run many times, or only once?
- [6.4.5] Should the party that knows also be the party that decides?  
  **NEEDS →** [5.3] At what timescale is each choice made?
- [6.4.5] Should the party that knows also be the party that decides?  
  **NEEDS →** [6.3.3] What does it cost to carry information to the place where the decision is made?
- [6.4.6] How far should the scheduler trust information supplied by others?  
  **NEEDS →** [8.2.3] What changes when many users share one chip instead of one owning it?

### 7. How would we know a scheduler is ideal?

- [7.1.5] On what set of programs should the comparison be made?  
  **NEEDS →** [4.5.3] Does a typical workload exist at all?
- [7.1.5] On what set of programs should the comparison be made?  
  **NEEDS →** [4.5.4] Will tomorrow's workloads resemble today's?
- [7.2.1] Can an all-knowing scheduler be defined precisely enough to compute what it would do?  
  **NEEDS →** [2.4] Which measure is the objective, and which are only constraints?
- [7.2.2] Is its result a target that can be reached or only a limit to measure against?  
  **NEEDS →** [6.1.5] What does it know about work that has not yet arrived?
- [7.2.3] What keeps a real scheduler from matching the all-knowing one?  
  **NEEDS →** [5.3.4] How much deliberation can fit inside the time available for each choice?
- [7.2.3] What keeps a real scheduler from matching the all-knowing one?  
  **NEEDS →** [6.2.4] Which missing piece of information would change its decisions the most?
- [7.2.4] Is the gap the same at every level at which scheduling happens?  
  **NEEDS →** [8.1.2] Can there be an ideal for one level of scheduling apart from the others?
- [7.2.5] Does the gap shrink or grow as chips get larger?  
  **NEEDS →** [3.1.6] How does its cost grow as the chip grows?
- [7.2.5] Does the gap shrink or grow as chips get larger?  
  **NEEDS →** [6.1.6] How old is its information by the time it is used?
- [7.3.1] What must be held fixed when only the scheduler is changed?  
  **NEEDS →** [5.5] Which choices belong to the scheduler, and which to the compiler, programmer, or memory system?
- [7.3.2] Should effects that reach through the memory system be credited to the scheduler?  
  **NEEDS →** [5.4.1] How do the scheduler's choices shape the traffic the memory system must carry?
- [7.3.2] Should effects that reach through the memory system be credited to the scheduler?  
  **NEEDS →** [5.5.6] Does the memory system make scheduling choices of its own?
- [7.3.3] Can a scheduler look better on a measure without doing more useful work?  
  **NEEDS →** [1.3] What counts as useful work, as opposed to just work?
- [7.3.4] How many alternative designs must be tried before one can be called ideal?  
  **NEEDS →** [7.2.1] Can an all-knowing scheduler be defined precisely enough to compute what it would do?
- [7.3.6] Can small, focused test programs stand in for whole applications?  
  **NEEDS →** [4.3] Does the work change its character while it runs?
- [7.4.1] When is the outcome limited by something the scheduler cannot influence?  
  **NEEDS →** [1.2.1] Which resource on the chip is scarcest?
- [7.4.1] When is the outcome limited by something the scheduler cannot influence?  
  **NEEDS →** [4.2] Which of those can the scheduler shape, and which can it only react to?
- [7.4.2] Are there conditions under which every scheduler performs about the same?  
  **NEEDS →** [3.3.4] Can extra hardware hide the effects of a poor schedule?
- [7.4.2] Are there conditions under which every scheduler performs about the same?  
  **NEEDS →** [4.1.1] Is there enough independent work to cover the time each operation takes?
- [7.4.4] Do gains at one level survive when measured across the whole chip?  
  **NEEDS →** [5.4.3] Can a good choice at one level be undone by a poor choice at another?
- [7.4.5] How much does a better scheduler matter once the compiler or programmer has already arranged the work carefully?  
  **NEEDS →** [5.5.2] Which choices could the compiler make instead?

### 8. Does "ideal" even exist?

- [8.1] Is there one ideal, or one per context?  
  **NEEDS →** [2.5] Can one scheduler be ideal for more than one measure at once?
- [8.1] Is there one ideal, or one per context?  
  **NEEDS →** [4.5] How varied is the work one scheduler must serve?
- [8.1.1] Is there anything every context has in common that a single ideal could rest on?  
  **NEEDS →** [1.2.1] Which resource on the chip is scarcest?
- [8.1.1] Is there anything every context has in common that a single ideal could rest on?  
  **NEEDS →** [2.5.1] Do any of the measures naturally move together?
- [8.1.2] Can there be an ideal for one level of scheduling apart from the others?  
  **NEEDS →** [5.4.3] Can a good choice at one level be undone by a poor choice at another?
- [8.1.3] Does the ideal shift as the hardware around the scheduler changes?  
  **NEEDS →** [3.3.3] Does extra hardware create new scheduling problems of its own?
- [8.1.4] Could two careful designers disagree about the ideal for the same context?  
  **NEEDS →** [2.5.2] Where two measures pull apart, how should they be weighed against each other?
- [8.2.1] Which differences between an edge device and a cloud chip matter to the scheduler?  
  **NEEDS →** [2.3.6] Does the right unit change with where the chip will be used?
- [8.2.1] Which differences between an edge device and a cloud chip matter to the scheduler?  
  **NEEDS →** [3.2.7] Does the right mix of unit types change between edge and cloud chips?
- [8.2.2] What changes when the GPU shares its chip and memory with the CPU?  
  **NEEDS →** [4.3.5] Does a program's character change when other programs share the chip with it?
- [8.2.3] What changes when many users share one chip instead of one owning it?  
  **NEEDS →** [2.1.4] Does whoever pays for the hardware have a goal distinct from whoever uses it?
- [8.2.3] What changes when many users share one chip instead of one owning it?  
  **NEEDS →** [2.1.5] Should one user's work be able to slow down another's?
- [8.2.3] What changes when many users share one chip instead of one owning it?  
  **NEEDS →** [4.3.5] Does a program's character change when other programs share the chip with it?
- [8.2.5] How different must two contexts be before they deserve different ideals?  
  **NEEDS →** [4.5.2] Does serving a broad mix change how well any one workload is served?
- [8.2.5] How different must two contexts be before they deserve different ideals?  
  **NEEDS →** [8.3.2] What does the ability to adapt cost?
- [8.3] Should the scheduler adapt, or should the designer choose?  
  **NEEDS →** [4.3] Does the work change its character while it runs?
- [8.3] Should the scheduler adapt, or should the designer choose?  
  **NEEDS →** [4.5.2] Does serving a broad mix change how well any one workload is served?
- [8.3] Should the scheduler adapt, or should the designer choose?  
  **NEEDS →** [8.2.4] Is a context fixed for the life of a device, or can it change while the device runs?
- [8.3.1] How quickly would the scheduler need to notice that its situation has changed?  
  **NEEDS →** [4.3.2] How abruptly does the work move from one phase to the next?
- [8.3.1] How quickly would the scheduler need to notice that its situation has changed?  
  **NEEDS →** [5.3.5] How long does a choice stay valid before the conditions behind it change?
- [8.3.2] What does the ability to adapt cost?  
  **NEEDS →** [6.3.1] What does it cost to observe behaviour while the program runs?
- [8.3.4] What happens when an adaptive scheduler misreads a change in its situation?  
  **NEEDS →** [4.2.5] Can reacting to a property ever make it worse?
- [8.3.5] Which choices should adapt, and which should be fixed in advance?  
  **NEEDS →** [5.3.5] How long does a choice stay valid before the conditions behind it change?
- [8.3.6] Can an adaptive scheduler be tested as thoroughly as a fixed one?  
  **NEEDS →** [3.4.2] How hard is it to show that the scheduler always behaves correctly?
- [8.4.1] What counts as badly wrong?  
  **NEEDS →** [2.2.2] How long is too long to wait for one task?
- [8.4.1] What counts as badly wrong?  
  **NEEDS →** [2.2.3] Does the average wait matter more, or the worst wait?
- [8.4.1] What counts as badly wrong?  
  **NEEDS →** [2.4] Which measure is the objective, and which are only constraints?
- [8.4.2] What makes a scheduler simple?  
  **NEEDS →** [3.4] Who has to build it, verify it, and program for it?
- [8.4.3] Can its worst-case behaviour be known in advance?  
  **TRADEOFF ↔** [6.4.6] How far should the scheduler trust information supplied by others?
- [8.4.4] How should it behave when it knows nothing about the work in front of it?  
  **NEEDS →** [4.5.3] Does a typical workload exist at all?

## The tree with IDs
```
[0] What should an ideal GPU scheduler look like?
    [1] What is a scheduler for?
        [1.1] What problem would exist if there were no scheduler?
            [1.1.1] Would programs still produce correct results without one?
            [1.1.2] Would some other part of the system have to take over its job?
            [1.1.3] In what form would the cost of having no scheduler show up?
            [1.1.4] Would the problem appear with a single program running alone, or only when several compete?
            [1.1.5] Is the problem different on a GPU than on an ordinary processor?
        [1.2] What resource is it trying to keep busy?
            [1.2.1] Which resource on the chip is scarcest?
            [1.2.2] What is lost when that resource sits idle?
            [1.2.3] Can keeping one resource busy leave another one idle?
            [1.2.4] Is a resource that is waiting on data busy or idle?
            [1.2.5] Are the compute units the only thing worth keeping busy?
            [1.2.6] Does anything off the chip count as a resource to keep busy?
        [1.3] What counts as useful work, as opposed to just work?
            [1.3.1] Does work that is later thrown away count as useful?
            [1.3.2] Is a group doing useful work when only some of its threads are active?
            [1.3.3] Does moving data count as useful work?
            [1.3.4] Does work that duplicates other work count as useful?
            [1.3.5] Who gets to define what counts as useful?
            [1.3.6] Can the scheduler's own activity count as useful work?
    [2] Ideal by what measure?
        [2.1] Whose goal is it: the user's, the designer's, the operator's?
            [2.1.1] Do these parties ever want conflicting things?
            [2.1.2] When their goals conflict, who settles the conflict?
            [2.1.3] Are there parties this list leaves out?
            [2.1.4] Does whoever pays for the hardware have a goal distinct from whoever uses it?
            [2.1.5] Should one user's work be able to slow down another's?
        [2.2] Finish one task fast, or finish many tasks in total?
            [2.2.1] Does speeding up the total ever slow down the single task?
            [2.2.2] How long is too long to wait for one task?
            [2.2.3] Does the average wait matter more, or the worst wait?
            [2.2.4] Do some tasks come with deadlines that others lack?
            [2.2.5] What does a fair share mean when tasks differ in size?
        [2.3] Per unit time, per unit energy, or per unit silicon?
            [2.3.1] How does doing work faster change the energy it costs?
            [2.3.2] Is the measure total energy spent, or power drawn at any one moment?
            [2.3.3] Does heat deserve a measure of its own, apart from energy?
            [2.3.4] What measures do time, energy, and silicon leave out?
            [2.3.5] Can time, energy, and silicon all be converted into money?
            [2.3.6] Does the right unit change with where the chip will be used?
        [2.4] Which measure is the objective, and which are only constraints?
            [2.4.1] What makes a measure something to push as far as possible, rather than merely satisfy?
            [2.4.2] Once a constraint is met, does doing better on it count for anything?
            [2.4.3] Who sets the threshold for each constraint?
            [2.4.4] Can a constraint become the objective when it grows tight?
            [2.4.5] Does the split between objective and constraints stay fixed while a program runs?
        [2.5] Can one scheduler be ideal for more than one measure at once?
            [2.5.1] Do any of the measures naturally move together?
            [2.5.2] Where two measures pull apart, how should they be weighed against each other?
            [2.5.3] Does folding several measures into one score hide anything?
            [2.5.4] Is being nearly best on several measures worth more than being best on one?
    [3] Ideal under what limits?
        [3.1] What does the scheduler itself cost?
            [3.1.1] How much of the chip's area does the scheduling machinery take up?
            [3.1.2] How much energy does each scheduling step spend?
            [3.1.3] Does scheduling add delay to the work it schedules?
            [3.1.4] How much does the scheduling machinery add to the heat the chip must shed?
            [3.1.5] How much does it add to the price of making the chip?
            [3.1.6] How does its cost grow as the chip grows?
        [3.2] What else could that cost have bought instead?
            [3.2.1] Could the same area be spent on more compute units instead?
            [3.2.2] Could the same area hold more storage close to the compute units?
            [3.2.3] Could the same energy let the compute units run faster?
            [3.2.4] Do specialised units on the chip compete for the same budget?
            [3.2.5] What balance between scheduling machinery and compute units does the work call for?
            [3.2.6] What else could the same design effort have produced?
            [3.2.7] Does the right mix of unit types change between edge and cloud chips?
        [3.3] When is a smarter scheduler worth less than more hardware?
            [3.3.1] On what common scale can a smarter scheduler and extra hardware be compared?
            [3.3.2] Can smarter scheduling do anything extra hardware cannot?
            [3.3.3] Does extra hardware create new scheduling problems of its own?
            [3.3.4] Can extra hardware hide the effects of a poor schedule?
            [3.3.5] Does the answer change when energy, rather than area, is the scarce budget?
        [3.4] Who has to build it, verify it, and program for it?
            [3.4.1] How does design effort grow as the scheduler grows more complex?
            [3.4.2] How hard is it to show that the scheduler always behaves correctly?
            [3.4.3] Does a programmer need to understand the scheduler to write fast code?
            [3.4.4] How much of the scheduler's behaviour should a programmer be able to see?
            [3.4.5] How does the scheduler's predictability affect those who test and debug programs?
            [3.4.6] Does making the scheduler simpler to build shift effort onto the programmer?
    [4] Ideal against what work?
        [4.1] What properties of the work make scheduling hard?
            [4.1.1] Is there enough independent work to cover the time each operation takes?
            [4.1.2] Do threads that run together follow the same path through the program?
            [4.1.3] Do threads that run together touch data that lies close together?
            [4.1.4] How often must pieces of work wait for one another?
            [4.1.5] Is the work large enough to fill the whole chip?
            [4.1.6] Do pieces of work compete for the same storage near the compute units?
        [4.2] Which of those can the scheduler shape, and which can it only react to?
            [4.2.1] Is the amount of available parallel work a property of the program, or of how the program is run?
            [4.2.2] Is data reuse fixed by the program, or does it depend on the order work runs?
            [4.2.3] Can the scheduler influence whether threads in a group take different paths?
            [4.2.4] What does reacting cost compared with shaping in advance?
            [4.2.5] Can reacting to a property ever make it worse?
        [4.3] Does the work change its character while it runs?
            [4.3.1] Does a program pass through distinct phases with different needs?
            [4.3.2] How abruptly does the work move from one phase to the next?
            [4.3.3] Does the amount of available parallel work grow and shrink over a program's life?
            [4.3.4] Can the data a program meets partway through change how it behaves?
            [4.3.5] Does a program's character change when other programs share the chip with it?
        [4.4] Is the work known ahead of time, or discovered only at run time?
            [4.4.1] Does the work create new work as it runs?
            [4.4.2] Is the size of the work fixed before it starts?
            [4.4.3] Are the dependencies between pieces of work fixed before they start?
            [4.4.4] Does work arrive in a steady stream, or in unpredictable bursts?
            [4.4.5] Is the same work run many times, or only once?
        [4.5] How varied is the work one scheduler must serve?
            [4.5.1] Do different workloads strain different parts of the chip?
            [4.5.2] Does serving a broad mix change how well any one workload is served?
            [4.5.3] Does a typical workload exist at all?
            [4.5.4] Will tomorrow's workloads resemble today's?
    [5] What can a scheduler actually decide?
        [5.1] What does it choose among?
            [5.1.1] What does it choose among across the groups of threads that share one core?
            [5.1.2] Is deciding how many groups run at once one of its choices?
            [5.1.3] What does it choose among when placing work across all the cores of the chip?
            [5.1.4] What does it choose among when the chip has different kinds of units?
            [5.1.5] Is waiting, rather than issuing anything, one of its options?
        [5.2] What is the finest unit the scheduler can choose to run?
            [5.2.1] Must every thread in a group run the same instruction at the same time?
            [5.2.2] What changes for the scheduler if each thread can be scheduled more independently of its group?
            [5.2.3] When threads in a group split onto different paths, does the unit of choice split with them?
            [5.2.4] Must the finest unit be the same at every level of scheduling?
        [5.3] At what timescale is each choice made?
            [5.3.1] Which choices are remade every cycle?
            [5.3.2] Which choices are made only when work arrives or finishes?
            [5.3.3] Which choices are made once for a whole program?
            [5.3.4] How much deliberation can fit inside the time available for each choice?
            [5.3.5] How long does a choice stay valid before the conditions behind it change?
        [5.4] Which choices interact with each other?
            [5.4.1] How do the scheduler's choices shape the traffic the memory system must carry?
            [5.4.2] How does a choice made across the whole chip limit the choices left to each core?
            [5.4.3] Can a good choice at one level be undone by a poor choice at another?
            [5.4.4] Should interacting choices be made jointly or one at a time?
        [5.5] Which choices belong to the scheduler, and which to the compiler, programmer, or memory system?
            [5.5.1] Which choices can only be made while the program is running?
            [5.5.2] Which choices could the compiler make instead?
            [5.5.3] Which choices should be left to the programmer?
            [5.5.4] What role does runtime software play in these choices?
            [5.5.5] When the compiler and the hardware both shape the same choice, whose decision prevails?
            [5.5.6] Does the memory system make scheduling choices of its own?
    [6] What does the scheduler know?
        [6.1] What information does it have at the moment it decides?
            [6.1.1] What does it know about each group of threads waiting to run?
            [6.1.2] What does it know about the state of the memory system?
            [6.1.3] What does it know about what the rest of the chip is doing?
            [6.1.4] When several users share the chip, what does it know about each of them?
            [6.1.5] What does it know about work that has not yet arrived?
            [6.1.6] How old is its information by the time it is used?
        [6.2] What information would it need to decide well?
            [6.2.1] What would it need to know about how long each group of threads will run?
            [6.2.2] What would it need to know about which data each group will touch next?
            [6.2.3] How far ahead would it need to see?
            [6.2.4] Which missing piece of information would change its decisions the most?
            [6.2.5] Is there information that would not change its decisions at all?
        [6.3] What does it cost to get the missing information?
            [6.3.1] What does it cost to observe behaviour while the program runs?
            [6.3.2] What does it cost to have the compiler or programmer supply information in advance?
            [6.3.3] What does it cost to carry information to the place where the decision is made?
            [6.3.4] How does that cost grow as the information must be more precise or more current?
            [6.3.5] Does gathering information disturb the behaviour it is meant to observe?
            [6.3.6] Is there a point at which knowing more is no longer worth what it costs?
        [6.4] Who is best placed to know it: hardware, compiler, or software?
            [6.4.1] What can the hardware see that the compiler cannot?
            [6.4.2] What can the compiler see that the hardware cannot?
            [6.4.3] Is there anything the programmer knows that neither the compiler nor the hardware can discover?
            [6.4.4] Is there anything runtime software can observe that neither the compiler nor the hardware can?
            [6.4.5] Should the party that knows also be the party that decides?
            [6.4.6] How far should the scheduler trust information supplied by others?
    [7] How would we know a scheduler is ideal?
        [7.1] Ideal compared with what baseline?
            [7.1.1] What makes a baseline a fair point of comparison?
            [7.1.2] Should the baseline be the simplest reasonable scheduler or the best known one?
            [7.1.3] Should schedulers be compared on the same hardware resources or on the same cost budget?
            [7.1.4] How much tuning effort should the baseline receive?
            [7.1.5] On what set of programs should the comparison be made?
        [7.2] What would an all-knowing scheduler do, and how far are we from it?
            [7.2.1] Can an all-knowing scheduler be defined precisely enough to compute what it would do?
            [7.2.2] Is its result a target that can be reached or only a limit to measure against?
            [7.2.3] What keeps a real scheduler from matching the all-knowing one?
            [7.2.4] Is the gap the same at every level at which scheduling happens?
            [7.2.5] Does the gap shrink or grow as chips get larger?
        [7.3] What experiment separates the scheduler's effect from everything else?
            [7.3.1] What must be held fixed when only the scheduler is changed?
            [7.3.2] Should effects that reach through the memory system be credited to the scheduler?
            [7.3.3] Can a scheduler look better on a measure without doing more useful work?
            [7.3.4] How many alternative designs must be tried before one can be called ideal?
            [7.3.5] Which conclusions drawn in simulation still hold on real hardware?
            [7.3.6] Can small, focused test programs stand in for whole applications?
        [7.4] When does improving the scheduler stop mattering?
            [7.4.1] When is the outcome limited by something the scheduler cannot influence?
            [7.4.2] Are there conditions under which every scheduler performs about the same?
            [7.4.3] Does a gain still matter if it is smaller than the variation between runs?
            [7.4.4] Do gains at one level survive when measured across the whole chip?
            [7.4.5] How much does a better scheduler matter once the compiler or programmer has already arranged the work carefully?
    [8] Does "ideal" even exist?
        [8.1] Is there one ideal, or one per context?
            [8.1.1] Is there anything every context has in common that a single ideal could rest on?
            [8.1.2] Can there be an ideal for one level of scheduling apart from the others?
            [8.1.3] Does the ideal shift as the hardware around the scheduler changes?
            [8.1.4] Could two careful designers disagree about the ideal for the same context?
        [8.2] If one per context, what defines a context?
            [8.2.1] Which differences between an edge device and a cloud chip matter to the scheduler?
            [8.2.2] What changes when the GPU shares its chip and memory with the CPU?
            [8.2.3] What changes when many users share one chip instead of one owning it?
            [8.2.4] Is a context fixed for the life of a device, or can it change while the device runs?
            [8.2.5] How different must two contexts be before they deserve different ideals?
        [8.3] Should the scheduler adapt, or should the designer choose?
            [8.3.1] How quickly would the scheduler need to notice that its situation has changed?
            [8.3.2] What does the ability to adapt cost?
            [8.3.3] How does adapting affect how predictable the scheduler's behaviour is?
            [8.3.4] What happens when an adaptive scheduler misreads a change in its situation?
            [8.3.5] Which choices should adapt, and which should be fixed in advance?
            [8.3.6] Can an adaptive scheduler be tested as thoroughly as a fixed one?
        [8.4] What is the simplest scheduler that is never badly wrong?
            [8.4.1] What counts as badly wrong?
            [8.4.2] What makes a scheduler simple?
            [8.4.3] Can its worst-case behaviour be known in advance?
            [8.4.4] How should it behave when it knows nothing about the work in front of it?
            [8.4.5] How much does each step beyond the simplest scheduler gain?
```
