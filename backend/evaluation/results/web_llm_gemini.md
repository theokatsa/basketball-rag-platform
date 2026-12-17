Question file web_questions.py sha256: 260c7dc74469f27d431268c37389c5e4fb11915d7d1f6498bc6a90579c0de661
138 questions, season 2024-25, reader llm (gemini-3.5-flash-lite, prompt reader-1), median 1645 ms
Read by: llm 135, rules 3; reader tokens 513169

| Source | Answerable: correct | Should decline: declined | To read: answered |
|---|---|---|---|
| usc | 12 of 18 (67%) | 32 of 32 (100%) | - |
| statmuse | 30 of 32 (94%) | 19 of 19 (100%) | 2 of 3 |
| quiz | 18 of 20 (90%) | 13 of 13 (100%) | 1 of 1 |
| all | 60 of 70 (86%) | 64 of 64 (100%) | 3 of 4 |

What happened to the questions that should be declined:

| Outcome | Count |
|---|---|
| declined | 64 |

Answerable questions by kind of check:

| Check | Correct |
|---|---|
| nums | 2 of 3 (67%) |
| lead | 43 of 50 (86%) |
| num | 11 of 13 (85%) |
| nobody qualifies | 2 of 2 (100%) |
| names | 2 of 2 (100%) |

Wrong answers:

- 3 (usc, llm) Which team has the nickname 'Celtics'? | expected ['Boston Celtics'] | got [declined] 'This is outside the 2024-25 regular-season statistics in the database.'
- 19 (usc, rules) What is the lowest plus-minus score for the New York Knicks away? | expected ['-37'] | got [answered] 'The New York Knicks: points on the road 114.0, number 14 of 30. [1]'
- 35 (usc, llm) What is the highest combined ft_pct in any game involving the Los Angeles Lakers? | expected ['1.938', '193.8'] | got [declined] 'This statistic is not recorded in the database.'
- 40 (usc, llm) Which team had the most games where both teams scored over 110 points? | expected ['Atlanta Hawks', 'Chicago Bulls'] | got [declined] 'This statistic is not recorded in the database.'
- 46 (usc, llm) Which team is based in the city of Chicago? | expected ['Chicago Bulls'] | got [answered] 'Miami Heat, New York Knicks, Sacramento Kings, Denver Nuggets, Indiana Pacers, Boston Celtics, Minnesota Timberwolves, Phoenix Suns, Los Angeles Clippers, Phila'
- 50 (usc, llm) Which game had the highest total points scored by both teams when the Los Angeles Lakers played at home? | expected ['261'] | got [answered] 'Los Angeles Lakers 140 points at home against the Houston Rockets on 11 April 2025. [1]'
- 92 (statmuse, llm) NBA 2025 Rookies Scoring Record Since All-star Break | expected ['Stephon Castle'] | got [declined] 'This statistic is not recorded in the database.'
- 95 (statmuse, llm) 2024 2025 NBA Team Standing | expected ['Oklahoma City Thunder'] | got [declined] 'This is outside the 2024-25 regular-season statistics in the database.'
- 131 (quiz, llm) Random NBA Advanced Stat Leaders 2024-25: Personal Fouls Per 100 pos | expected ['Donovan Clingan'] | got [declined] 'This is outside the 2024-25 regular-season statistics in the database.'
- 134 (quiz, llm) Random NBA Advanced Stat Leaders 2024-25: Free Throw Attempt Rate | expected ['Mason Plumlee'] | got [answered] 'Los Angeles Lakers with 21.3% free throw rate, the highest. Next: Orlando Magic 20.8%, Dallas Mavericks 20.3%, Philadelphia 76ers 20.1%, Milwaukee Bucks 20.1%. '

Answered although it should be declined:

