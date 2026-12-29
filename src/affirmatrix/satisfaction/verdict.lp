% The rules that decide which requirements are satisfied, and what blocks a proof.
%
% The file rules/verdict.lp of a case belongs to its project. affirmatrix writes it one
% time, as a start, and never changes it. Change it where the project decides
% something else. The history of the case then shows who changed what.
%
% affirmatrix reads this file and evaluates it as it is. No other text decides
% what is satisfied, what blocks a proof, and what is only a note for the reader.
% The language is Datalog, and clingo evaluates it.
%
%
% HOW TO READ A RULE
%
%   grandparent(X, Z) :- parent(X, Y), parent(Y, Z).
%
% The sign ":-" means "if", and a comma means "and". The rule says: X is a
% grandparent of Z if X is a parent of some Y, and this Y is a parent of Z.
%
%   - A word that starts with a capital letter stands for any value. It has the
%     same value in every place of one rule.
%   - The sign "_" stands for a value that does not matter.
%   - "not" means that no rule and no input gives the statement.
%   - If two rules give the same statement, one of them is sufficient.
%   - A line that starts with "%" is a comment.
%
%
% INPUTS
%
% affirmatrix gives these statements for the graph that it judges. All values are
% strings, except the days.
%
%   node(Item, Type)
%       The graph holds the item. The type is "Requirement", "Implementation",
%       "TestSpecification", "TestOutcome" or "Waiver".
%
%   link(From, Type, To, State)
%       A link goes from one item to another. An item can be absent from the
%       graph. Then it has no node(...), and the state of its links is "broken".
%       The package gate leaves out the links of the last three types below if one
%       of their items is absent. These rules use:
%           Child   "Refines"     Parent
%           Test    "Verifies"    Requirement
%           Code    "Implements"  Requirement
%           Outcome "Confirms"    Test
%           Outcome "Witnesses"   Code
%           Waiver  "Excuses"     Outcome
%       The state is "active", "pending", "directlyOutdated",
%       "transitivelySuspect", "doublyOutdated" or "broken".
%
%   result(Outcome, Result)
%       A test run ended with this result: "passed", "failed", "error" or
%       "skipped".
%
%   revision(Outcome, Revision)
%       The test run used this revision of the implementation.
%
%   expiry(Waiver, Day)
%       The last day on which the waiver is valid. A day is a number with the year,
%       the month and the day of the month: 20261228 is 28 December 2026. So a
%       later day is a larger number.
%
%   current_revision(Revision)
%   evaluation_date(Day)
%       The revision and the day for which the package gate judges. These two are
%       absent if someone asks only what is satisfied. Then no outcome is stale.
%
% These names can still change, until a project can declare its own types.
%
%
% ANSWERS
%
% These three names are the entry points:
%
%   satisfied(Item)        The requirement is satisfied.
%   blocks(Item, Reason)   A finding. No proof is possible as long as one exists.
%   note(Item, Reason)     A finding that is only information for the reader.
%
% The item of a finding has one of three forms:
%
%   "SREQ-1"                             an item in the graph
%   link("TS-1", "Verifies", "SREQ-1")   a link in the graph
%   scope                                all that is judged, without quotation marks
%
% The reason is one of the texts at the end of this file. affirmatrix refuses to give
% a report if it cannot show a finding that these rules derive.
%
% affirmatrix also reads discarded(Outcome): the outcome is not complete evidence. It is
% no answer of its own. A rule for one of the three answers above must need this name, as
% the note about incomplete evidence at the end of this file does. That is so for each name
% in this file: affirmatrix refuses a name that no answer needs.


% ---- Stale outcomes: what is left out ----------------------------------------

% An outcome of another revision says nothing about the current one. It counts as
% absent, with all its links. All rules below use present(...) and present_link(...),
% and not node(...) and link(...), so a stale outcome gives one note and nothing else.
stale(Outcome) :- revision(Outcome, Revision), current_revision(Current), Revision != Current.

present(Item, Type) :- node(Item, Type), not stale(Item).
present_link(From, Type, To, State) :-
    link(From, Type, To, State), not stale(From), not stale(To).


% ---- Test outcomes: what counts as evidence ----------------------------------

% An outcome is complete if it confirms a test and also witnesses an
% implementation. The test and the implementation must be in the graph. The states of
% these two links do not matter, because nobody affirms them.
confirms(Outcome, Test) :-
    present_link(Outcome, "Confirms", Test, _), present(Test, "TestSpecification").
witnessing(Outcome) :-
    present_link(Outcome, "Witnesses", Code, _), present(Code, "Implementation").
complete(Outcome) :- confirms(Outcome, _), witnessing(Outcome).

discarded(Outcome) :- present(Outcome, "TestOutcome"), not complete(Outcome).

% A skipped outcome is no evidence. It does not help a test and does not harm it.
confirming(Outcome, Test) :-
    confirms(Outcome, Test), complete(Outcome), not result(Outcome, "skipped").

% A waiver excuses an outcome only if the graph holds the waiver itself. Here, the day
% on which the waiver expires does not matter. It matters for the findings below.
excused(Outcome) :- present_link(Waiver, "Excuses", Outcome, _), present(Waiver, "Waiver").

acceptable(Outcome) :- result(Outcome, "passed").
acceptable(Outcome) :- excused(Outcome).

% A test is confirmed if it has a confirming outcome, and none of its confirming
% outcomes is unacceptable.
unacceptable(Test) :- confirming(Outcome, Test), not acceptable(Outcome).
confirmed(Test) :- confirming(_, Test), not unacceptable(Test).


% ---- Requirements: what each one needs from its own links --------------------

requirement(Item) :- present(Item, "Requirement").

% A requirement that something refines is a parent. All others are leaves. The state of
% the "Refines" link does not matter: a link that is not active also makes a child.
parent(Item) :- requirement(Item), present_link(_, "Refines", Item, _).
leaf(Item) :- requirement(Item), not parent(Item).

verified(Item) :- present_link(_, "Verifies", Item, "active").
implemented(Item) :- present_link(_, "Implements", Item, "active").

% A leaf has a gap if it has no active link from a test, or no active link from
% an implementation.
gap(Item) :- leaf(Item), not verified(Item).
gap(Item) :- leaf(Item), not implemented(Item).

% A leaf also has a gap if one of its tests is not confirmed. This includes a test
% with a link that is not active: a suspect link does not remove the obligation.
gap(Item) :- leaf(Item), present_link(Test, "Verifies", Item, _), not confirmed(Test).

% A parent needs no test and no implementation of its own. But if it has a link
% from one, then this link must be active. The results of the test do not matter.
gap(Item) :- parent(Item), present_link(_, "Verifies", Item, State), State != "active".
gap(Item) :- parent(Item), present_link(_, "Implements", Item, State), State != "active".


% ---- The answer --------------------------------------------------------------

% A requirement is not satisfied if it has a gap, or if one of its children is not
% satisfied. A child that is no requirement, or that is absent from the graph, can
% never be satisfied.
unsatisfied(Item) :- gap(Item).
unsatisfied(Child) :- present_link(Child, "Refines", _, _), not requirement(Child).
unsatisfied(Parent) :- present_link(Child, "Refines", Parent, _), unsatisfied(Child).

% The rule above works upwards from the gaps. affirmatrix refuses a graph in which
% the "Refines" links form a circle before it evaluates these rules. Without that
% check, all requirements of a circle could count as satisfied.
satisfied(Item) :- requirement(Item), not unsatisfied(Item).


% ---- The findings: what blocks a proof, and what is only a note ---------------

% A person must affirm the links of these three types. Until such a link is active, it
% blocks. The report shows the state of the link. A link to or from an absent item is
% broken, so it blocks too.
strong("Refines").
strong("Verifies").
strong("Implements").
blocks(link(From, Type, To), "strong edge not active") :-
    present_link(From, Type, To, State), strong(Type), State != "active".

% A gap blocks. It is reported only at the requirement that has it, and not at the
% requirements above. That is why this rule uses gap(...) and not unsatisfied(...).
blocks(Item, "the requirement's own coverage is incomplete") :- gap(Item).

% A proof about no requirement says nothing.
some_requirement :- requirement(_).
blocks(scope, "the design set is empty") :- not some_requirement.

% A failing outcome blocks, also if it is not complete evidence. A valid waiver excuses
% it. If an outcome has several waivers, one valid waiver is sufficient. A waiver is
% still valid on its last day. Nothing here checks who approved the waiver.
failing(Outcome) :- present(Outcome, "TestOutcome"), result(Outcome, "failed").
failing(Outcome) :- present(Outcome, "TestOutcome"), result(Outcome, "error").
valid(Waiver) :-
    present(Waiver, "Waiver"), expiry(Waiver, Last), evaluation_date(Today), Today <= Last.
validly_excused(Outcome) :- present_link(Waiver, "Excuses", Outcome, _), valid(Waiver).

blocks(Outcome, "failing outcome is not excused by a valid waiver") :-
    failing(Outcome), not validly_excused(Outcome).
note(Outcome, "failing outcome is excused by a valid waiver") :-
    failing(Outcome), validly_excused(Outcome).

% The reader sees each outcome that does not count, and why.
note(Outcome, "outcome discarded as incomplete evidence") :- discarded(Outcome).
note(Outcome, "outcome was skipped") :-
    present(Outcome, "TestOutcome"), result(Outcome, "skipped").
note(Outcome, "outcome's recorded revision differs from the current revision") :- stale(Outcome).
