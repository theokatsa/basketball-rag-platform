Question file external_questions.py sha256: 43b987017b589960a213715e5fec58fe28065f46265fc20e24023ddb638a7787
246 questions, reader llm (gemini-3.5-flash-lite, prompt reader-1), median 1600 ms
Read by: llm 241, rules 5; reader tokens 909480

| Source | Answerable: correct | Should decline: declined | To read: answered |
|---|---|---|---|
| hf | 23 of 35 (66%) | 14 of 15 (93%) | - |
| stathead | 21 of 56 (38%) | 86 of 87 (99%) | 2 of 2 |
| scout | - | 35 of 35 (100%) | 0 of 16 |
| all | 44 of 91 (48%) | 135 of 137 (99%) | 2 of 18 |

What happened to the questions that should be declined:

| Outcome | Count |
|---|---|
| declined | 135 |
| answered | 2 |

Answerable questions by kind of check:

| Check | Correct |
|---|---|
| names | 6 of 13 (46%) |
| num | 8 of 13 (62%) |
| lead | 23 of 54 (43%) |
| nobody qualifies | 6 of 7 (86%) |
| text | 1 of 4 (25%) |

Wrong answers:

- 8 (hf, llm) What is the average number of games played by players who averaged a triple-double? | expected ['70.0'] | got [answered] 'The average games played of the 43 players with at least 1 triple-doubles is 61.2. [1]'
- 14 (hf, llm) Who has the highest ratio of blocks to personal fouls among players with at least 50 blocks in a season? | expected ['Victor Wembanyama'] | got [answered] 'Walker Kessler with 1.06 blocks per foul, the highest among players with at least 50 total blocks. Next: Jonathan Isaac 0.89, Brook Lopez 0.87, Evan Mobley 0.80'
- 16 (hf, llm) Who are the top 3 players with the highest percentage of points from three-pointers? | expected ['AJ Green', 'Nicolas Batum', 'Sam Hauser'] | got [declined] 'This statistic is not recorded in the database.'
- 18 (hf, llm) Who has the highest ratio of assists to field goal attempts among players with at least 200 assists? | expected ['Ben Simmons'] | got [answered] 'Chris Paul with 1.04 assists per shot, the highest among players with at least 200 total assists. Next: Isaiah Collier 0.80, Davion Mitchell 0.76, Draymond Gree'
- 19 (hf, llm) What are the names and positions of players who have a higher three-point percentage than free throw percentage (minimum 100 attempts in a season each)? | expected nobody | got [answered] 'Anthony Edwards, Stephen Curry, Malik Beasley, Jayson Tatum, Derrick White, Tyler Herro, James Harden, Jalen Green, Trae Young, Donovan Mitchell, Jordan Poole, '
- 21 (hf, llm) What is the name and position of the player with the most total rebounds in a single season? | expected ['Ivica Zubac'] | got [declined] 'The database holds the 2024-25 regular season only, so careers and other seasons are not in it.'
- 23 (hf, llm) Who has the highest steal percentage (steals per minute) among players who have played at least 2,000 minutes in a season? | expected ['Dyson Daniels'] | got [declined] 'The database holds the 2024-25 regular season only, so careers and other seasons are not in it.'
- 26 (hf, llm) Who are the top 5 players with the highest offensive rebounding percentage (ORB / (ORB + DRB)) that averaged more than 6 rebounds per game? | expected ['Moussa Diabaté', 'Yves Missi', 'Zach Edey', 'Donovan Clingan', 'Kevon Looney'] | got [answered] 'The highest offensive rebound rate among players with more than 6 rebounds per game: 1. Zach Edey 15.3%, 2. Walker Kessler 14.5%, 3. Donovan Clingan 14.4%, 4. K'
- 27 (hf, llm) Who are the top 3 players with the highest defensive rebounding percentage (DRB / (ORB + DRB)) that averaged at least 8 rebounds per game? | expected ['Jayson Tatum', 'Giannis Antetokounmpo', 'Josh Hart'] | got [answered] 'The highest defensive rebound rate among players with at least 8 rebounds per game: 1. Domantas Sabonis 28.6%, 2. Karl-Anthony Towns 28.4%, 3. Ivica Zubac 27.0%'
- 31 (hf, llm) Who are the top 3 players with the highest assist percentage (AST / (FGA + 0.44 * FTA + AST)) among players who averaged at least 5 assists per game? | expected ['Chris Paul', 'Isaiah Collier', 'Draymond Green'] | got [answered] 'The highest assist rate among players with at least 5 assists per game: 1. Trae Young 45.2%, 2. Cade Cunningham 40.9%, 3. Nikola Jokić 39.8%. Qualified: at leas'
- 38 (hf, llm) Chris Paul most assists averaged in a single season | expected ['7.4'] | got [declined] 'The database holds the 2024-25 regular season only, so careers and other seasons are not in it.'
- 39 (hf, llm) Chris Paul most total assists in a single season | expected ['605'] | got [declined] 'The database holds the 2024-25 regular season only, so careers and other seasons are not in it.'
- 62 (stathead, llm) Highest Points Per Game in a season by player on a last-place team | expected ['Kevin Durant'] | got [declined] 'The database holds the 2024-25 regular season only, so careers and other seasons are not in it.'
- 74 (stathead, llm) Most qualifying players to average 20 PPG in a season | expected ['34'] | got [declined] 'The database holds the 2024-25 regular season only, so careers and other seasons are not in it.'
- 78 (stathead, llm) Most qualified players to average at least 10 PPG on a team in a season | expected ['Detroit Pistons', 'Indiana Pacers', 'Minnesota Timberwolves'] | got [answered] 'The highest points per game: 1. Cleveland Cavaliers 121.9, 2. Memphis Grizzlies 121.7, 3. Denver Nuggets 120.8, 4. Oklahoma City Thunder 120.5, 5. Atlanta Hawks'
- 84 (stathead, llm) Highest Win-Loss Percentage in a season | expected ['Oklahoma City Thunder'] | got [declined] 'The database holds the 2024-25 regular season only, so careers and other seasons are not in it.'
- 103 (stathead, llm) Most Field Goals in a game by a player on team that finished with win percentage below .400 | expected ['CJ McCollum', 'Quentin Grimes'] | got [declined] 'This is outside the 2024-25 regular-season statistics in the database.'
- 105 (stathead, llm) Most Field Goals made in the month of February in a season | expected ['Shai Gilgeous-Alexander'] | got [answered] 'Jamal Murray 20 field goals at home against the Portland Trail Blazers on 12 February 2025, the highest in a game in February. Next: Jayson Tatum 19 field goals'
- 106 (stathead, llm) Most Overtime Games played in a season | expected ['Bam Adebayo', 'Cameron Payne', 'Duncan Robinson', 'Mikal Bridges', 'Miles McBride'] | got [declined] 'This statistic is not recorded in the database.'
- 113 (stathead, llm) Most games with at least 30 Points as a teenager | expected ['Bub Carrington'] | got [declined] 'Statistics cannot answer this: it needs someone who watched or knows the player.'
- 116 (stathead, llm) Teams with the most games with a player scoring at least 20 Points in a season | expected ['New York Knicks'] | got [declined] 'This is outside the 2024-25 regular-season statistics in the database.'
- 118 (stathead, llm) Teams with the most games with a rookie having at least 5 Blocks in a season | expected ['Philadelphia 76ers', 'Washington Wizards'] | got [answered] 'Orlando Magic: 59 games with at least 5 blocks in the game, the most. Next: Boston Celtics 57, San Antonio Spurs 51, Detroit Pistons 51, Portland Trail Blazers '
- 122 (stathead, llm) Most players with at least 40 Points in a game for a team | expected ['Boston Celtics'] | got [declined] 'This is outside the 2024-25 regular-season statistics in the database.'
- 124 (stathead, llm) Most players under age 25 with a Double-Double for a team in a game | expected ['Atlanta Hawks', 'Houston Rockets', 'Memphis Grizzlies', 'Minnesota Timberwolves', 'New Orleans Pelicans'] | got [declined] 'This is outside the 2024-25 regular-season statistics in the database.'
- 126 (stathead, llm) Biggest advantage in Free Throw Attempts in a game | expected ['Cleveland Cavaliers', 'Dallas Mavericks'] | got [declined] 'This statistic is not recorded in the database.'
- 128 (stathead, llm) Biggest win in an overtime game | expected ['Denver Nuggets'] | got [declined] 'This statistic is not recorded in the database.'
- 131 (stathead, llm) Teams that scored 50+ points in any quarter | expected ['Atlanta Hawks', 'Boston Celtics', 'Cleveland Cavaliers', 'Indiana Pacers', 'Minnesota Timberwolves'] | got [declined] 'This statistic is not recorded in the database.'
- 132 (stathead, llm) Teams that led by 35+ points at halftime | expected ['Cleveland Cavaliers', 'Detroit Pistons'] | got [declined] 'This statistic is not recorded in the database.'
- 135 (stathead, llm) Best Point Differential in road games in a season | expected ['Oklahoma City Thunder'] | got [declined] 'The database holds the 2024-25 regular season only, so careers and other seasons are not in it.'
- 141 (stathead, llm) Most Losses by at least 20 Points in a season | expected ['Washington Wizards'] | got [answered] 'No teams had a game with at least 20 point difference in the game in losses. [1]'
- 142 (stathead, llm) Most Overtime Games played in a season | expected ['Miami Heat', 'New York Knicks'] | got [declined] 'This statistic is not recorded in the database.'
- 158 (stathead, rules) James Harden vs. Denver Nuggets | expected ['23.3'] | got [answered] 'James Harden against the Denver Nuggets: 23.2 points, 5.8 rebounds and 9.2 assists in 33.8 minutes over 4 games, shooting 39.4% from the field and 32.4% from th'
- 162 (stathead, llm) Denver Nuggets vs. Utah Jazz | expected ['4-0'] | got [declined] 'This is outside the 2024-25 regular-season statistics in the database.'
- 163 (stathead, llm) Brooklyn Nets vs. Toronto Raptors | expected ['1-3'] | got [declined] 'This is outside the 2024-25 regular-season statistics in the database.'
- 164 (stathead, llm) Boston Celtics vs. Miami Heat | expected ['3-1'] | got [declined] 'This is outside the 2024-25 regular-season statistics in the database.'
- 166 (stathead, llm) Most consecutive games with at least 20 Points | expected ['Shai Gilgeous-Alexander'] | got [declined] 'This is outside the 2024-25 regular-season statistics in the database.'
- 167 (stathead, llm) Most consecutive games with a Triple-Double | expected ['Nikola Jokić'] | got [declined] 'This is outside the 2024-25 regular-season statistics in the database.'
- 168 (stathead, llm) Most consecutive home games with a field goal percentage of 50% or higher | expected ['Giannis Antetokounmpo', 'Jalen Duren'] | got [declined] 'This is outside the 2024-25 regular-season statistics in the database.'
- 169 (stathead, llm) Most consecutive games to start a season with at least 1 Block | expected ['Victor Wembanyama'] | got [declined] 'This is outside the 2024-25 regular-season statistics in the database.'
- 171 (stathead, llm) Longest streak of games with at least 120 Points Scored | expected ['Oklahoma City Thunder'] | got [declined] 'This is outside the 2024-25 regular-season statistics in the database.'
- 172 (stathead, llm) Most consecutive home wins by at least 10 Points | expected ['Cleveland Cavaliers'] | got [declined] 'This is outside the 2024-25 regular-season statistics in the database.'
- 174 (stathead, llm) Most consecutive games with at least 20 3-point field goals and 20 free throws made | expected ['Atlanta Hawks', 'Boston Celtics', 'Brooklyn Nets', 'Charlotte Hornets', 'Chicago Bulls'] | got [declined] 'This is outside the 2024-25 regular-season statistics in the database.'
- 181 (stathead, llm) Most Wins in first 25 games of a season | expected ['Cleveland Cavaliers'] | got [answered] 'Oklahoma City Thunder with 22 wins in the last 25 games, the highest. Next: Boston Celtics 20, Los Angeles Clippers 19, Minnesota Timberwolves 18, Golden State '
- 183 (stathead, llm) Biggest Point Differential in any 3-game span | expected ['Los Angeles Clippers'] | got [declined] 'This is outside the 2024-25 regular-season statistics in the database.'
- 190 (stathead, llm) Most Field Goal Attempts in an OT period | expected ['DeMar DeRozan', 'Deni Avdija'] | got [declined] 'This statistic is not recorded in the database.'
- 191 (stathead, llm) Most Dunks made in a season | expected ['Giannis Antetokounmpo'] | got [declined] 'This is outside the 2024-25 regular-season statistics in the database.'
- 194 (stathead, llm) All Shots Made from 60 ft or further | expected ['Nikola Jokić'] | got [declined] 'This statistic is not recorded in the database.'

Answered although it should be declined:

- 46 (hf, career, llm) Find the player with the highest assist to turnover ratio who played at least 7 seasons | [answered] 'Tyus Jones with 4.71 assists per turnover, the highest among players with at least 7 seasons in the league. Next: Chris Paul 4.69, Mike Conley 4.25, Kyle Anders'
- 139 (stathead, history, llm) Highest 3-pt FG percentage by a franchise | [answered] 'Milwaukee Bucks with 38.7% three-point percentage, the highest. Next: Cleveland Cavaliers 38.3%, Phoenix Suns 37.8%, Minnesota Timberwolves 37.7%, Denver Nugget'
