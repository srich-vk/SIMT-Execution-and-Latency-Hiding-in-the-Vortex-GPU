What should an ideal GPU scheduler look like?
│
├── What is a scheduler for?
│   ├── What problem would exist if there were no scheduler?
│   │   ├── Would programs still produce correct results without one?
│   │   ├── Would some other part of the system have to take over its job?
│   │   ├── In what form would the cost of having no scheduler show up?
│   │   ├── Would the problem appear with a single program running alone, or only when several compete?
│   │   └── Is the problem different on a GPU than on an ordinary processor?
│   │
│   ├── What resource is it trying to keep busy?
│   │   ├── Which resource on the chip is scarcest?
│   │   ├── What is lost when that resource sits idle?
│   │   ├── Can keeping one resource busy leave another one idle?
│   │   ├── Is a resource that is waiting on data busy or idle?
│   │   ├── Are the compute units the only thing worth keeping busy?
│   │   └── Does anything off the chip count as a resource to keep busy?
│   │
│   └── What counts as useful work, as opposed to just work?
│       ├── Does work that is later thrown away count as useful?
│       ├── Is a group doing useful work when only some of its threads are active?
│       ├── Does moving data count as useful work?
│       ├── Does work that duplicates other work count as useful?
│       ├── Who gets to define what counts as useful?
│       └── Can the scheduler's own activity count as useful work?
│
├── Ideal by what measure?
│   ├── Whose goal is it: the user's, the designer's, the operator's?
│   │   ├── Do these parties ever want conflicting things?
│   │   ├── When their goals conflict, who settles the conflict?
│   │   ├── Are there parties this list leaves out?
│   │   ├── Does whoever pays for the hardware have a goal distinct from whoever uses it?
│   │   └── Should one user's work be able to slow down another's?
│   │
│   ├── Finish one task fast, or finish many tasks in total?
│   │   ├── Does speeding up the total ever slow down the single task?
│   │   ├── How long is too long to wait for one task?
│   │   ├── Does the average wait matter more, or the worst wait?
│   │   ├── Do some tasks come with deadlines that others lack?
│   │   └── What does a fair share mean when tasks differ in size?
│   │
│   ├── Per unit time, per unit energy, or per unit silicon?
│   │   ├── How does doing work faster change the energy it costs?
│   │   ├── Is the measure total energy spent, or power drawn at any one moment?
│   │   ├── Does heat deserve a measure of its own, apart from energy?
│   │   ├── What measures do time, energy, and silicon leave out?
│   │   ├── Can time, energy, and silicon all be converted into money?
│   │   └── Does the right unit change with where the chip will be used?
│   │
│   ├── Which measure is the objective, and which are only constraints?
│   │   ├── What makes a measure something to push as far as possible, rather than merely satisfy?
│   │   ├── Once a constraint is met, does doing better on it count for anything?
│   │   ├── Who sets the threshold for each constraint?
│   │   ├── Can a constraint become the objective when it grows tight?
│   │   └── Does the split between objective and constraints stay fixed while a program runs?
│   │
│   └── Can one scheduler be ideal for more than one measure at once?
│       ├── Do any of the measures naturally move together?
│       ├── Where two measures pull apart, how should they be weighed against each other?
│       ├── Does folding several measures into one score hide anything?
│       └── Is being nearly best on several measures worth more than being best on one?
│
├── Ideal under what limits?
│   ├── What does the scheduler itself cost?
│   │   ├── How much of the chip's area does the scheduling machinery take up?
│   │   ├── How much energy does each scheduling step spend?
│   │   ├── Does scheduling add delay to the work it schedules?
│   │   ├── How much does the scheduling machinery add to the heat the chip must shed?
│   │   ├── How much does it add to the price of making the chip?
│   │   └── How does its cost grow as the chip grows?
│   │
│   ├── What else could that cost have bought instead?
│   │   ├── Could the same area be spent on more compute units instead?
│   │   ├── Could the same area hold more storage close to the compute units?
│   │   ├── Could the same energy let the compute units run faster?
│   │   ├── Do specialised units on the chip compete for the same budget?
│   │   ├── What balance between scheduling machinery and compute units does the work call for?
│   │   ├── What else could the same design effort have produced?
│   │   └── Does the right mix of unit types change between edge and cloud chips?
│   │
│   ├── When is a smarter scheduler worth less than more hardware?
│   │   ├── On what common scale can a smarter scheduler and extra hardware be compared?
│   │   ├── Can smarter scheduling do anything extra hardware cannot?
│   │   ├── Does extra hardware create new scheduling problems of its own?
│   │   ├── Can extra hardware hide the effects of a poor schedule?
│   │   └── Does the answer change when energy, rather than area, is the scarce budget?
│   │
│   └── Who has to build it, verify it, and program for it?
│       ├── How does design effort grow as the scheduler grows more complex?
│       ├── How hard is it to show that the scheduler always behaves correctly?
│       ├── Does a programmer need to understand the scheduler to write fast code?
│       ├── How much of the scheduler's behaviour should a programmer be able to see?
│       ├── How does the scheduler's predictability affect those who test and debug programs?
│       └── Does making the scheduler simpler to build shift effort onto the programmer?
│
├── Ideal against what work?
│   ├── What properties of the work make scheduling hard?
│   │   ├── Is there enough independent work to cover the time each operation takes?
│   │   ├── Do threads that run together follow the same path through the program?
│   │   ├── Do threads that run together touch data that lies close together?
│   │   ├── How often must pieces of work wait for one another?
│   │   ├── Is the work large enough to fill the whole chip?
│   │   └── Do pieces of work compete for the same storage near the compute units?
│   │
│   ├── Which of those can the scheduler shape, and which can it only react to?
│   │   ├── Is the amount of available parallel work a property of the program, or of how the program is run?
│   │   ├── Is data reuse fixed by the program, or does it depend on the order work runs?
│   │   ├── Can the scheduler influence whether threads in a group take different paths?
│   │   ├── What does reacting cost compared with shaping in advance?
│   │   └── Can reacting to a property ever make it worse?
│   │
│   ├── Does the work change its character while it runs?
│   │   ├── Does a program pass through distinct phases with different needs?
│   │   ├── How abruptly does the work move from one phase to the next?
│   │   ├── Does the amount of available parallel work grow and shrink over a program's life?
│   │   ├── Can the data a program meets partway through change how it behaves?
│   │   └── Does a program's character change when other programs share the chip with it?
│   │
│   ├── Is the work known ahead of time, or discovered only at run time?
│   │   ├── Does the work create new work as it runs?
│   │   ├── Is the size of the work fixed before it starts?
│   │   ├── Are the dependencies between pieces of work fixed before they start?
│   │   ├── Does work arrive in a steady stream, or in unpredictable bursts?
│   │   └── Is the same work run many times, or only once?
│   │
│   └── ★ How varied is the work one scheduler must serve?
│       ├── Do different workloads strain different parts of the chip?
│       ├── Does serving a broad mix change how well any one workload is served?
│       ├── Does a typical workload exist at all?
│       └── Will tomorrow's workloads resemble today's?
│
├── What can a scheduler actually decide?
│   ├── What does it choose among?
│   │   ├── What does it choose among across the groups of threads that share one core?
│   │   ├── Is deciding how many groups run at once one of its choices?
│   │   ├── What does it choose among when placing work across all the cores of the chip?
│   │   ├── What does it choose among when the chip has different kinds of units?
│   │   └── Is waiting, rather than issuing anything, one of its options?
│   │
│   ├── ★ What is the finest unit the scheduler can choose to run?
│   │   ├── Must every thread in a group run the same instruction at the same time?
│   │   ├── What changes for the scheduler if each thread can be scheduled more independently of its group?
│   │   ├── When threads in a group split onto different paths, does the unit of choice split with them?
│   │   └── Must the finest unit be the same at every level of scheduling?
│   │
│   ├── At what timescale is each choice made?
│   │   ├── Which choices are remade every cycle?
│   │   ├── Which choices are made only when work arrives or finishes?
│   │   ├── Which choices are made once for a whole program?
│   │   ├── How much deliberation can fit inside the time available for each choice?
│   │   └── How long does a choice stay valid before the conditions behind it change?
│   │
│   ├── Which choices interact with each other?
│   │   ├── How do the scheduler's choices shape the traffic the memory system must carry?
│   │   ├── How does a choice made across the whole chip limit the choices left to each core?
│   │   ├── Can a good choice at one level be undone by a poor choice at another?
│   │   └── Should interacting choices be made jointly or one at a time?
│   │
│   └── Which choices belong to the scheduler, and which to the compiler, programmer, or memory system?
│       ├── Which choices can only be made while the program is running?
│       ├── Which choices could the compiler make instead?
│       ├── Which choices should be left to the programmer?
│       ├── What role does runtime software play in these choices?
│       ├── When the compiler and the hardware both shape the same choice, whose decision prevails?
│       └── Does the memory system make scheduling choices of its own?
│
├── What does the scheduler know?
│   ├── What information does it have at the moment it decides?
│   │   ├── What does it know about each group of threads waiting to run?
│   │   ├── What does it know about the state of the memory system?
│   │   ├── What does it know about what the rest of the chip is doing?
│   │   ├── When several users share the chip, what does it know about each of them?
│   │   ├── What does it know about work that has not yet arrived?
│   │   └── How old is its information by the time it is used?
│   │
│   ├── What information would it need to decide well?
│   │   ├── What would it need to know about how long each group of threads will run?
│   │   ├── What would it need to know about which data each group will touch next?
│   │   ├── How far ahead would it need to see?
│   │   ├── Which missing piece of information would change its decisions the most?
│   │   └── Is there information that would not change its decisions at all?
│   │
│   ├── What does it cost to get the missing information?
│   │   ├── What does it cost to observe behaviour while the program runs?
│   │   ├── What does it cost to have the compiler or programmer supply information in advance?
│   │   ├── What does it cost to carry information to the place where the decision is made?
│   │   ├── How does that cost grow as the information must be more precise or more current?
│   │   ├── Does gathering information disturb the behaviour it is meant to observe?
│   │   └── Is there a point at which knowing more is no longer worth what it costs?
│   │
│   └── Who is best placed to know it: hardware, compiler, or software?
│       ├── What can the hardware see that the compiler cannot?
│       ├── What can the compiler see that the hardware cannot?
│       ├── Is there anything the programmer knows that neither the compiler nor the hardware can discover?
│       ├── Is there anything runtime software can observe that neither the compiler nor the hardware can?
│       ├── Should the party that knows also be the party that decides?
│       └── How far should the scheduler trust information supplied by others?
│
├── How would we know a scheduler is ideal?
│   ├── Ideal compared with what baseline?
│   │   ├── What makes a baseline a fair point of comparison?
│   │   ├── Should the baseline be the simplest reasonable scheduler or the best known one?
│   │   ├── Should schedulers be compared on the same hardware resources or on the same cost budget?
│   │   ├── How much tuning effort should the baseline receive?
│   │   └── On what set of programs should the comparison be made?
│   │
│   ├── What would an all-knowing scheduler do, and how far are we from it?
│   │   ├── Can an all-knowing scheduler be defined precisely enough to compute what it would do?
│   │   ├── Is its result a target that can be reached or only a limit to measure against?
│   │   ├── What keeps a real scheduler from matching the all-knowing one?
│   │   ├── Is the gap the same at every level at which scheduling happens?
│   │   └── Does the gap shrink or grow as chips get larger?
│   │
│   ├── What experiment separates the scheduler's effect from everything else?
│   │   ├── What must be held fixed when only the scheduler is changed?
│   │   ├── Should effects that reach through the memory system be credited to the scheduler?
│   │   ├── Can a scheduler look better on a measure without doing more useful work?
│   │   ├── How many alternative designs must be tried before one can be called ideal?
│   │   ├── Which conclusions drawn in simulation still hold on real hardware?
│   │   └── Can small, focused test programs stand in for whole applications?
│   │
│   └── When does improving the scheduler stop mattering?
│       ├── When is the outcome limited by something the scheduler cannot influence?
│       ├── Are there conditions under which every scheduler performs about the same?
│       ├── Does a gain still matter if it is smaller than the variation between runs?
│       ├── Do gains at one level survive when measured across the whole chip?
│       └── How much does a better scheduler matter once the compiler or programmer has already arranged the work carefully?
│
└── Does "ideal" even exist?
    ├── Is there one ideal, or one per context?
    │   ├── Is there anything every context has in common that a single ideal could rest on?
    │   ├── Can there be an ideal for one level of scheduling apart from the others?
    │   ├── Does the ideal shift as the hardware around the scheduler changes?
    │   └── Could two careful designers disagree about the ideal for the same context?
    │
    ├── If one per context, what defines a context?
    │   ├── Which differences between an edge device and a cloud chip matter to the scheduler?
    │   ├── What changes when the GPU shares its chip and memory with the CPU?
    │   ├── What changes when many users share one chip instead of one owning it?
    │   ├── Is a context fixed for the life of a device, or can it change while the device runs?
    │   └── How different must two contexts be before they deserve different ideals?
    │
    ├── Should the scheduler adapt, or should the designer choose?
    │   ├── How quickly would the scheduler need to notice that its situation has changed?
    │   ├── What does the ability to adapt cost?
    │   ├── How does adapting affect how predictable the scheduler's behaviour is?
    │   ├── What happens when an adaptive scheduler misreads a change in its situation?
    │   ├── Which choices should adapt, and which should be fixed in advance?
    │   └── Can an adaptive scheduler be tested as thoroughly as a fixed one?
    │
    └── What is the simplest scheduler that is never badly wrong?
        ├── What counts as badly wrong?
        ├── What makes a scheduler simple?
        ├── Can its worst-case behaviour be known in advance?
        ├── How should it behave when it knows nothing about the work in front of it?
        └── How much does each step beyond the simplest scheduler gain?




