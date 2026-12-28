% The rules that decide the state of each link.
%
% affirmatrix reads this file and evaluates it as it is. No other text decides the
% state of a link. The language is Datalog, and clingo evaluates it. These rules are
% the same for every project. They run first and alone. Other rules, for example in
% verdict.lp, get the states as an input and cannot change them.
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
% INPUT
%
% affirmatrix gives one statement for each link of the current sources:
%
%   link(From, Type, To, Comparison)
%       A link goes from one item to another. An item is a number here, because its
%       name does not matter for the state. The link points up:
%           Child   "Refines"     Parent
%           Test    "Verifies"    Requirement
%           Code    "Implements"  Requirement
%           Outcome "Confirms"    Test
%           Outcome "Witnesses"   Code
%           Waiver  "Excuses"     Outcome
%
%       The comparison is the result of a check that affirmatrix does before. It
%       looks at the content of the two items, today and at the last affirmation of
%       the link. The result is one of these four:
%           "absentEnd"      At least one of the two items does not exist in the
%                            sources.
%           "neverAffirmed"  Both items exist, and no affirmation of the link holds.
%           "matching"       The link is affirmed, and the content is the same.
%           "differing"      The link is affirmed, and the content of at least one
%                            item is not the same.
%
%
% ANSWER
%
%   state(From, Type, To, State)
%       The state of the link. Each link must get exactly one state. affirmatrix
%       refuses to give an answer if a link has no state or two.


% ---- Strong links ------------------------------------------------------------

% Only links of these three types carry suspicion. The other three types are evidence:
% if a test result is out of date, somebody runs the test again. Nobody has to judge the
% links above it again. If all
% items have the types that are shown above, no strong link points at an outcome or at a
% waiver. An evidence link then does not receive suspicion from below.
strong("Refines").
strong("Verifies").
strong("Implements").


% ---- How suspicion goes up ---------------------------------------------------

% A link depends on the strong links that point at the item where it starts, then on
% the strong links that point at the items where those start, and so on. An example is a
% requirement A that refines B, and a test that verifies A. The link from A to B depends
% on the link from the test to A.
%
% The next two rules use each other, and so they follow this path up, over any number
% of levels.

% A link is disturbed if its own comparison is not "matching", or if it starts at an
% item that is unsettled.
disturbed(From, Type, To) :- link(From, Type, To, Comparison), Comparison != "matching".
disturbed(From, Type, To) :- link(From, Type, To, _), unsettled(From).

% An item is unsettled if a strong link that points at it is disturbed.
unsettled(Item) :- disturbed(_, Type, Item), strong(Type).


% ---- The state ---------------------------------------------------------------

% If an item is absent, there is nothing to compare. If there is no affirmation, there
% is nothing to compare with. The links below do not matter in these two cases.
state(From, Type, To, "broken") :- link(From, Type, To, "absentEnd").
state(From, Type, To, "pending") :- link(From, Type, To, "neverAffirmed").

% An affirmed link has one of four states. Two questions decide which one: is its own
% content the same, and is every link that it depends on active?
state(From, Type, To, "active") :-
    link(From, Type, To, "matching"), not unsettled(From).
state(From, Type, To, "directlyOutdated") :-
    link(From, Type, To, "differing"), not unsettled(From).
state(From, Type, To, "transitivelySuspect") :-
    link(From, Type, To, "matching"), unsettled(From).
state(From, Type, To, "doublyOutdated") :-
    link(From, Type, To, "differing"), unsettled(From).
