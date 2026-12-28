% The rules that decide which requirements are satisfied.
%
% affirmatrix reads this file and evaluates it as it is. No other text decides
% the verdict on satisfaction. The language is Datalog, and clingo evaluates it.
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
% affirmatrix gives these statements for the whole graph. All values are strings.
%
%   node(Item, Type)
%       The graph holds the item. The type is "Requirement", "Implementation",
%       "TestSpecification", "TestOutcome" or "Waiver".
%
%   link(From, Type, To, State)
%       A link goes from one item to another. An item can be absent from the
%       graph. Then it has no node(...), but its links are here. These rules use:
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
% These names can still change, until a project can declare its own types.
%
%
% ANSWERS
%
%   satisfied(Item)      The requirement is satisfied. This is the entry point.
%   discarded(Outcome)   The outcome is not complete, so it is not evidence.


% ---- Test outcomes: what counts as evidence ----------------------------------

% An outcome is complete if it confirms a test and also witnesses an
% implementation. The states of these two links do not matter, because nobody
% affirms them.
complete(Outcome) :- link(Outcome, "Confirms", _, _), link(Outcome, "Witnesses", _, _).

discarded(Outcome) :- node(Outcome, "TestOutcome"), not complete(Outcome).

% A skipped outcome is no evidence. It does not help a test and does not harm it.
confirming(Outcome, Test) :-
    link(Outcome, "Confirms", Test, _), complete(Outcome), not result(Outcome, "skipped").

% A waiver excuses an outcome only if the graph holds the waiver itself.
excused(Outcome) :- link(Waiver, "Excuses", Outcome, _), node(Waiver, "Waiver").

acceptable(Outcome) :- result(Outcome, "passed").
acceptable(Outcome) :- excused(Outcome).

% A test is confirmed if it has a confirming outcome, and none of its confirming
% outcomes is unacceptable.
unacceptable(Test) :- confirming(Outcome, Test), not acceptable(Outcome).
confirmed(Test) :- confirming(_, Test), not unacceptable(Test).


% ---- Requirements: what each one needs from its own links --------------------

requirement(Item) :- node(Item, "Requirement").

% A requirement that something refines is a parent. All others are leaves.
parent(Item) :- requirement(Item), link(_, "Refines", Item, _).
leaf(Item) :- requirement(Item), not parent(Item).

verified(Item) :- link(_, "Verifies", Item, "active").
implemented(Item) :- link(_, "Implements", Item, "active").

% A leaf has a gap if it has no active link from a test, or no active link from
% an implementation.
gap(Item) :- leaf(Item), not verified(Item).
gap(Item) :- leaf(Item), not implemented(Item).

% A leaf also has a gap if one of its tests is not confirmed. This includes a test
% with a link that is not active: a suspect link does not remove the obligation.
gap(Item) :- leaf(Item), link(Test, "Verifies", Item, _), not confirmed(Test).

% A parent needs no test and no implementation of its own. But if it has a link
% from one, then this link must be active. The results of the test do not matter.
gap(Item) :- parent(Item), link(_, "Verifies", Item, State), State != "active".
gap(Item) :- parent(Item), link(_, "Implements", Item, State), State != "active".


% ---- The answer --------------------------------------------------------------

% A requirement is not satisfied if it has a gap, or if one of its children is not
% satisfied. A child that is no requirement, or that is absent from the graph, can
% never be satisfied.
unsatisfied(Item) :- gap(Item).
unsatisfied(Child) :- link(Child, "Refines", _, _), not requirement(Child).
unsatisfied(Parent) :- link(Child, "Refines", Parent, _), unsatisfied(Child).

% The rule above works upwards from the gaps. affirmatrix refuses a graph in which
% the "Refines" links form a circle before it evaluates these rules. Without that
% check, all requirements of a circle could count as satisfied.
satisfied(Item) :- requirement(Item), not unsatisfied(Item).
