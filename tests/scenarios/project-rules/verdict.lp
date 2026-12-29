% The rules of the water-heater project. An open test failure is only a note here, because
% the team decides about each failure in its own review. Everything else must be complete.

% A requirement needs a test and an implementation, or other requirements below it. Only
% links that a person has affirmed count.
supported(Item) :- link(_, "Refines", Item, "active").
supported(Item) :-
    link(Test, "Verifies", Item, "active"), link(_, "Implements", Item, "active"), ran(Test).
ran(Test) :- link(Outcome, "Confirms", Test, _), result(Outcome, "passed").
ran(Test) :- link(Outcome, "Confirms", Test, _), result(Outcome, "failed").

satisfied(Item) :- node(Item, "Requirement"), supported(Item).

% The one rule that says what blocks a proof.
blocks(Item, "the requirement has no support") :- node(Item, "Requirement"), not supported(Item).

note(Outcome, "the team has an open test failure") :- result(Outcome, "failed").
