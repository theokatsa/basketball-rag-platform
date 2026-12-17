Question file external_questions.py sha256: 43b987017b589960a213715e5fec58fe28065f46265fc20e24023ddb638a7787
246 questions, season 2023-24, reader llm (gemini-3.5-flash-lite, prompt reader-1), median 1684 ms
Read by: llm 240, rules 6; reader tokens 909045

| Source | Answerable: correct | Should decline: declined | To read: answered |
|---|---|---|---|
| hf | 24 of 35 (69%) | 14 of 15 (93%) | - |
| stathead | 22 of 56 (39%) | 85 of 87 (98%) | 2 of 2 |
| scout | - | 35 of 35 (100%) | 0 of 16 |
| all | 46 of 91 (51%) | 134 of 137 (98%) | 2 of 18 |

What happened to the questions that should be declined:

| Outcome | Count |
|---|---|
| declined | 134 |
| answered | 3 |

Answerable questions by kind of check:

| Check | Correct |
|---|---|
| names | 4 of 12 (33%) |
| nobody qualifies | 8 of 12 (67%) |
| lead | 27 of 52 (52%) |
| num | 7 of 11 (64%) |
| text | 0 of 4 (0%) |

Wrong answers:

- 8 (hf, llm) What is the average number of games played by players who averaged a triple-double? | expected nobody | got [answered] 'The average games played of the 37 players with at least 1 triple-doubles is 67.6. [1]'
- 16 (hf, llm) Who are the top 3 players with the highest percentage of points from three-pointers? | expected ['Sam Merrill', 'Caleb Houstan', 'Sam Hauser'] | got [declined] 'This statistic is not recorded in the database.'
- 19 (hf, llm) What are the names and positions of players who have a higher three-point percentage than free throw percentage (minimum 100 attempts in a season each)? | expected nobody | got [answered] 'Grayson Allen, Mike Conley, Norman Powell, Bradley Beal, CJ McCollum, Jalen Williams, Jamal Murray, Jalen Smith, Rui Hachimura, Aaron Nesmith, Herbert Jones, Ka'
- 21 (hf, llm) What is the name and position of the player with the most total rebounds in a single season? | expected ['Domantas Sabonis'] | got [declined] 'The database holds the 2024-25 regular season only, so careers and other seasons are not in it.'
- 23 (hf, llm) Who has the highest steal percentage (steals per minute) among players who have played at least 2,000 minutes in a season? | expected ['Alex Caruso'] | got [declined] 'This statistic is not recorded in the database.'
- 26 (hf, llm) Who are the top 5 players with the highest offensive rebounding percentage (ORB / (ORB + DRB)) that averaged more than 6 rebounds per game? | expected ['Clint Capela', "Day'Ron Sharpe", 'Saddiq Bey', 'Precious Achiuwa', 'Isaiah Hartenstein'] | got [answered] "The highest offensive rebound rate among players with more than 6 rebounds per game: 1. Andre Drummond 18.7%, 2. Day'Ron Sharpe 16.3%, 3. Clint Capela 15.7%, 4."
- 27 (hf, llm) Who are the top 3 players with the highest defensive rebounding percentage (DRB / (ORB + DRB)) that averaged at least 8 rebounds per game? | expected ['Luka Dončić', 'Jayson Tatum', 'Karl-Anthony Towns'] | got [answered] 'The highest defensive rebound rate among players with at least 8 rebounds per game: 1. Andre Drummond 33.1%, 2. Domantas Sabonis 29.5%, 3. Jalen Duren 28.5%. Qu'
- 31 (hf, llm) Who are the top 3 players with the highest assist percentage (AST / (FGA + 0.44 * FTA + AST)) among players who averaged at least 5 assists per game? | expected ['Chris Paul', 'Tre Jones', 'Tyus Jones'] | got [answered] 'The highest assist rate among players with at least 5 assists per game: 1. Tyrese Haliburton 44.4%, 2. Luka Dončić 42.8%, 3. T.J. McConnell 40.6%. Qualified: at'
- 35 (hf, llm) Nba players to average 30+ points per game with 60+ fg% in a single season | expected ['Giannis Antetokounmpo'] | got [declined] 'The database holds the 2024-25 regular season only, so careers and other seasons are not in it.'
- 38 (hf, llm) Chris Paul most assists averaged in a single season | expected ['6.8'] | got [declined] 'The database holds the 2024-25 regular season only, so careers and other seasons are not in it.'
- 39 (hf, llm) Chris Paul most total assists in a single season | expected ['393'] | got [declined] 'The database holds the 2024-25 regular season only, so careers and other seasons are not in it.'
- 62 (stathead, llm) Highest Points Per Game in a season by player on a last-place team | expected ["De'Aaron Fox"] | got [declined] 'This is outside the 2024-25 regular-season statistics in the database.'
- 74 (stathead, llm) Most qualifying players to average 20 PPG in a season | expected ['38'] | got [answered] 'There were 3191 games with at least 20 points per game, by 50 players. Most: Paolo Banchero 80, Pascal Siakam 80, Anthony Edwards 79, DeMar DeRozan 79, Nikola J'
- 78 (stathead, llm) Most qualified players to average at least 10 PPG on a team in a season | expected ['Denver Nuggets', 'Indiana Pacers', 'Los Angeles Clippers', 'Minnesota Timberwolves', 'Sacramento Kings'] | got [declined] 'This is outside the 2024-25 regular-season statistics in the database.'
- 99 (stathead, llm) At least 70 Points in a loss | expected nobody | got [answered] 'in losses. [1]'
- 103 (stathead, llm) Most Field Goals in a game by a player on team that finished with win percentage below .400 | expected ['Desmond Bane'] | got [declined] 'This is outside the 2024-25 regular-season statistics in the database.'
- 106 (stathead, llm) Most Overtime Games played in a season | expected ['Coby White', 'Nikola Vučević'] | got [declined] 'This statistic is not recorded in the database.'
- 112 (stathead, llm) Most games with at least 40 Minutes Played as a rookie | expected nobody | got [answered] 'Brandon Miller: 5 games with at least 40 minutes in the game, the most. Next: Kris Murray 4, Keyonte George 3, GG Jackson 3, Jordan Hawkins 2. [1]'
- 113 (stathead, llm) Most games with at least 30 Points as a teenager | expected ['GG Jackson'] | got [declined] 'Statistics cannot answer this: it needs someone who watched or knows the player.'
- 116 (stathead, llm) Teams with the most games with a player scoring at least 20 Points in a season | expected ['Boston Celtics'] | got [declined] 'This is outside the 2024-25 regular-season statistics in the database.'
- 122 (stathead, llm) Most players with at least 40 Points in a game for a team | expected ['Dallas Mavericks'] | got [declined] 'This is outside the 2024-25 regular-season statistics in the database.'
- 124 (stathead, rules) Most players under age 25 with a Double-Double for a team in a game | expected ['Houston Rockets', 'San Antonio Spurs', 'Washington Wizards'] | got [answered] 'The average double-doubles was 2247 per player and game. Calculated from all games. [1]'
- 126 (stathead, llm) Biggest advantage in Free Throw Attempts in a game | expected ['Memphis Grizzlies'] | got [declined] 'This statistic is not recorded in the database.'
- 128 (stathead, llm) Biggest win in an overtime game | expected ['Dallas Mavericks'] | got [declined] 'This statistic is not recorded in the database.'
- 131 (stathead, llm) Teams that scored 50+ points in any quarter | expected ['Indiana Pacers', 'Los Angeles Lakers'] | got [declined] 'This statistic is not recorded in the database.'
- 132 (stathead, llm) Teams that led by 35+ points at halftime | expected ['Milwaukee Bucks', 'Toronto Raptors', 'Utah Jazz', 'Boston Celtics', 'Atlanta Hawks'] | got [declined] 'This statistic is not recorded in the database.'
- 135 (stathead, llm) Best Point Differential in road games in a season | expected ['Boston Celtics'] | got [declined] 'The database holds the 2024-25 regular season only, so careers and other seasons are not in it.'
- 142 (stathead, llm) Most Overtime Games played in a season | expected ['Chicago Bulls'] | got [declined] 'This statistic is not recorded in the database.'
- 157 (stathead, llm) Stephen Curry vs. Phoenix Suns | expected ['24.3'] | got [answered] 'Stephen Curry 24.2 points per game against the Phoenix Suns. [1]'
- 161 (stathead, rules) Cleveland Cavaliers vs. Detroit Pistons | expected ['4-0'] | got [answered] 'On 2 December 2023 the Cleveland Cavaliers beat the Detroit Pistons 110-101 away. Best for the Cleveland Cavaliers: Max Strus 22 points, 5 rebounds, 5 assists; '
- 162 (stathead, rules) Denver Nuggets vs. Utah Jazz | expected ['3-1'] | got [answered] 'On 30 October 2023 the Denver Nuggets beat the Utah Jazz 110-102 at home. Best for the Denver Nuggets: Nikola Jokić 27 points, 10 rebounds, 11 assists; Jamal Mu'
- 163 (stathead, llm) Brooklyn Nets vs. Toronto Raptors | expected ['3-1'] | got [answered] 'Brooklyn Nets 110.4 points per game; Toronto Raptors 112.4 points per game. Toronto Raptors is higher. [1]'
- 164 (stathead, llm) Boston Celtics vs. Miami Heat | expected ['3-0'] | got [declined] 'This is outside the 2024-25 regular-season statistics in the database.'
- 166 (stathead, llm) Most consecutive games with at least 20 Points | expected ['Joel Embiid'] | got [declined] 'This is outside the 2024-25 regular-season statistics in the database.'
- 167 (stathead, llm) Most consecutive games with a Triple-Double | expected ['Luka Dončić'] | got [declined] 'This is outside the 2024-25 regular-season statistics in the database.'
- 168 (stathead, llm) Most consecutive home games with a field goal percentage of 50% or higher | expected ['Ivica Zubac'] | got [declined] 'This is outside the 2024-25 regular-season statistics in the database.'
- 169 (stathead, llm) Most consecutive games to start a season with at least 1 Block | expected ['Nic Claxton'] | got [declined] 'This is outside the 2024-25 regular-season statistics in the database.'
- 171 (stathead, llm) Longest streak of games with at least 120 Points Scored | expected ['Utah Jazz'] | got [declined] 'This is outside the 2024-25 regular-season statistics in the database.'
- 172 (stathead, llm) Most consecutive home wins by at least 10 Points | expected ['Boston Celtics'] | got [declined] 'This is outside the 2024-25 regular-season statistics in the database.'
- 174 (stathead, llm) Most consecutive games with at least 20 3-point field goals and 20 free throws made | expected ['Boston Celtics'] | got [declined] 'This is outside the 2024-25 regular-season statistics in the database.'
- 177 (stathead, llm) Most Assists in any 5-game span by a teenager | expected ['GG Jackson'] | got [declined] 'This statistic is not recorded in the database.'
- 183 (stathead, llm) Biggest Point Differential in any 3-game span | expected ['Oklahoma City Thunder'] | got [declined] 'This is outside the 2024-25 regular-season statistics in the database.'
- 190 (stathead, llm) Most Field Goal Attempts in an OT period | expected ['Dejounte Murray', 'Mikal Bridges'] | got [declined] 'This statistic is not recorded in the database.'
- 191 (stathead, llm) Most Dunks made in a season | expected ['Giannis Antetokounmpo'] | got [declined] 'This is outside the 2024-25 regular-season statistics in the database.'
- 194 (stathead, llm) All Shots Made from 60 ft or further | expected ['Mikal Bridges', 'Naji Marshall'] | got [declined] 'This statistic is not recorded in the database.'

Answered although it should be declined:

- 46 (hf, career, llm) Find the player with the highest assist to turnover ratio who played at least 7 seasons | [answered] 'Tyus Jones with 7.35 assists per turnover, the highest among players with at least 7 seasons in the league. Next: Chris Paul 5.17, Justin Holiday 4.79, Fred Van'
- 139 (stathead, history, llm) Highest 3-pt FG percentage by a franchise | [answered] 'Oklahoma City Thunder with 38.9% three-point percentage, the highest. Next: Boston Celtics 38.8%, Minnesota Timberwolves 38.7%, New Orleans Pelicans 38.3%, Phoe'
- 146 (stathead, history, llm) Most games with at least 20 3-pt FG made by a franchise | [answered] 'Boston Celtics: 15 games with at least 20 threes in the game, the most. Next: Cleveland Cavaliers 9, Golden State Warriors 8, Dallas Mavericks 8, Milwaukee Buck'
