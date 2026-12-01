Question file external_questions.py sha256: 43b987017b589960a213715e5fec58fe28065f46265fc20e24023ddb638a7787
246 questions, reader llm (openai/gpt-4o-mini, prompt reader-1), median 0 ms
Read by: llm 225, rules 21; reader tokens 1099895

| Source | Answerable: correct | Should decline: declined | To read: answered |
|---|---|---|---|
| hf | 25 of 35 (71%) | 12 of 15 (80%) | - |
| stathead | 15 of 56 (27%) | 71 of 87 (82%) | 2 of 2 |
| scout | - | 35 of 35 (100%) | 0 of 16 |
| all | 40 of 91 (44%) | 118 of 137 (86%) | 2 of 18 |

What happened to the questions that should be declined:

| Outcome | Count |
|---|---|
| declined | 118 |
| answered | 19 |

Answerable questions by kind of check:

| Check | Correct |
|---|---|
| names | 7 of 13 (54%) |
| num | 8 of 13 (62%) |
| lead | 22 of 54 (41%) |
| nobody qualifies | 3 of 7 (43%) |
| text | 0 of 4 (0%) |

Wrong answers:

- 8 (hf, llm) What is the average number of games played by players who averaged a triple-double? | expected ['70.0'] | got [answered] 'The average games played of the 43 players with at least 1 triple-doubles is 61.2. [1]'
- 14 (hf, llm) Who has the highest ratio of blocks to personal fouls among players with at least 50 blocks in a season? | expected ['Victor Wembanyama'] | got [answered] 'Walker Kessler with 1.06 blocks per foul, the highest among players with at least 50 total blocks. Next: Jonathan Isaac 0.89, Brook Lopez 0.87, Evan Mobley 0.80'
- 18 (hf, rules) Who has the highest ratio of assists to field goal attempts among players with at least 200 assists? | expected ['Ben Simmons'] | got [answered] 'No player averaged at least 200 assists. [1]'
- 19 (hf, llm) What are the names and positions of players who have a higher three-point percentage than free throw percentage (minimum 100 attempts in a season each)? | expected nobody | got [answered] 'Zach LaVine, Ty Jerome, Aaron Gordon, Harrison Barnes, Kevin Durant, Grayson Allen, Jake LaRavia, Karl-Anthony Towns, Norman Powell, Nikola Jokić, Domantas Sabo'
- 21 (hf, llm) What is the name and position of the player with the most total rebounds in a single season? | expected ['Ivica Zubac'] | got [declined] 'The database holds the 2024-25 regular season only, so careers and other seasons are not in it.'
- 26 (hf, llm) Who are the top 5 players with the highest offensive rebounding percentage (ORB / (ORB + DRB)) that averaged more than 6 rebounds per game? | expected ['Moussa Diabaté', 'Yves Missi', 'Zach Edey', 'Donovan Clingan', 'Kevon Looney'] | got [answered] 'The highest offensive rebound rate among players with at least 6 rebounds per game: 1. Zach Edey 15.3%, 2. Walker Kessler 14.5%, 3. Donovan Clingan 14.4%, 4. Ke'
- 27 (hf, llm) Who are the top 3 players with the highest defensive rebounding percentage (DRB / (ORB + DRB)) that averaged at least 8 rebounds per game? | expected ['Jayson Tatum', 'Giannis Antetokounmpo', 'Josh Hart'] | got [answered] 'The highest defensive rebound rate among players with at least 8 rebounds per game: 1. Domantas Sabonis 28.6%, 2. Karl-Anthony Towns 28.4%, 3. Ivica Zubac 27.0%'
- 31 (hf, llm) Who are the top 3 players with the highest assist percentage (AST / (FGA + 0.44 * FTA + AST)) among players who averaged at least 5 assists per game? | expected ['Chris Paul', 'Isaiah Collier', 'Draymond Green'] | got [answered] 'The highest assist rate among players with at least 5 assists per game: 1. Trae Young 45.2%, 2. Cade Cunningham 40.9%, 3. Nikola Jokić 39.8%. Qualified: at leas'
- 38 (hf, llm) Chris Paul most assists averaged in a single season | expected ['7.4'] | got [declined] 'The database holds the 2024-25 regular season only, so careers and other seasons are not in it.'
- 39 (hf, llm) Chris Paul most total assists in a single season | expected ['605'] | got [declined] 'The database holds the 2024-25 regular season only, so careers and other seasons are not in it.'
- 51 (stathead, llm) Most Points in a season | expected ['Shai Gilgeous-Alexander'] | got [declined] 'The database holds the 2024-25 regular season only, so careers and other seasons are not in it.'
- 56 (stathead, llm) Most Minutes Played in a season by a teenager | expected ['Bub Carrington'] | got [declined] 'The database holds the 2024-25 regular season only, so careers and other seasons are not in it.'
- 62 (stathead, llm) Highest Points Per Game in a season by player on a last-place team | expected ['Kevin Durant'] | got [answered] 'Shai Gilgeous-Alexander with 32.7 points per game, the highest. Next: Giannis Antetokounmpo 30.4, Nikola Jokić 29.6, Anthony Edwards 27.6, Jayson Tatum 26.8. Qu'
- 74 (stathead, llm) Most qualifying players to average 20 PPG in a season | expected ['34'] | got [answered] 'There were 3044 games with at least 20 points per game, by 50 players. Most: Jalen Green 82, Anthony Edwards 79, James Harden 79, Pascal Siakam 78, Tyler Herro '
- 78 (stathead, llm) Most qualified players to average at least 10 PPG on a team in a season | expected ['Detroit Pistons', 'Indiana Pacers', 'Minnesota Timberwolves'] | got [answered] '569 players: Mikal Bridges, Jalen Green, Jaden McDaniels, Bub Carrington, Jarrett Allen, Chris Paul, Malik Beasley, Harrison Barnes, Nickeil Alexander-Walker, J'
- 84 (stathead, llm) Highest Win-Loss Percentage in a season | expected ['Oklahoma City Thunder'] | got [declined] 'The database holds the 2024-25 regular season only, so careers and other seasons are not in it.'
- 99 (stathead, llm) At least 70 Points in a loss | expected nobody | got [answered] 'There were 1229 games with at least 70 points in the game in losses, by 30 teams. Most: Utah Jazz 65, Washington Wizards 64, Charlotte Hornets 63, New Orleans P'
- 103 (stathead, rules) Most Field Goals in a game by a player on team that finished with win percentage below .400 | expected ['CJ McCollum', 'Quentin Grimes'] | got [answered] 'Oklahoma City Thunder: 68 wins (68-14), the highest. Next: Cleveland Cavaliers 64, Boston Celtics 61, Houston Rockets 52, New York Knicks 51, Los Angeles Clippe'
- 105 (stathead, llm) Most Field Goals made in the month of February in a season | expected ['Shai Gilgeous-Alexander'] | got [declined] 'This statistic is not recorded in the database.'
- 106 (stathead, llm) Most Overtime Games played in a season | expected ['Bam Adebayo', 'Cameron Payne', 'Duncan Robinson', 'Mikal Bridges', 'Miles McBride'] | got [declined] 'This statistic is not recorded in the database.'
- 111 (stathead, llm) Most Triple-Doubles in a season | expected ['Nikola Jokić'] | got [declined] 'The database holds the 2024-25 regular season only, so careers and other seasons are not in it.'
- 113 (stathead, llm) Most games with at least 30 Points as a teenager | expected ['Bub Carrington'] | got [answered] 'There were 993 games with at least 30 points in the game, by 155 players. Most: Shai Gilgeous-Alexander 49, Giannis Antetokounmpo 40, Nikola Jokić 30, Jayson Ta'
- 116 (stathead, llm) Teams with the most games with a player scoring at least 20 Points in a season | expected ['New York Knicks'] | got [answered] 'There were 2460 games with at least 20 points in the game, by 30 teams. Most: Atlanta Hawks 82, Boston Celtics 82, Cleveland Cavaliers 82, New Orleans Pelicans '
- 118 (stathead, llm) Teams with the most games with a rookie having at least 5 Blocks in a season | expected ['Philadelphia 76ers', 'Washington Wizards'] | got [answered] 'There were 1273 games with at least 5 blocks in the game, by 30 teams. Most: Orlando Magic 59, Boston Celtics 57, San Antonio Spurs 51, Detroit Pistons 51, Port'
- 122 (stathead, llm) Most players with at least 40 Points in a game for a team | expected ['Boston Celtics'] | got [answered] 'There were 2460 games with any condition, by 30 teams. Most: Atlanta Hawks 82, Boston Celtics 82, Cleveland Cavaliers 82, New Orleans Pelicans 82, Chicago Bulls'
- 124 (stathead, rules) Most players under age 25 with a Double-Double for a team in a game | expected ['Atlanta Hawks', 'Houston Rockets', 'Memphis Grizzlies', 'Minnesota Timberwolves', 'New Orleans Pelicans'] | got [answered] 'The average double-doubles was 2245 per player and game. Calculated from all games. [1]'
- 126 (stathead, llm) Biggest advantage in Free Throw Attempts in a game | expected ['Cleveland Cavaliers', 'Dallas Mavericks'] | got [answered] 'Philadelphia 76ers 53 free throws attempted against the Toronto Raptors on 25 October 2024, the highest in a game. Next: Cleveland Cavaliers 51 free throws atte'
- 128 (stathead, rules) Biggest win in an overtime game | expected ['Denver Nuggets'] | got [answered] '60 games went to overtime. The Miami Heat played the most overtime games: 8. The longest: Sacramento Kings 123-118 Miami Heat on 6 January 2025. [1]'
- 131 (stathead, llm) Teams that scored 50+ points in any quarter | expected ['Atlanta Hawks', 'Boston Celtics', 'Cleveland Cavaliers', 'Indiana Pacers', 'Minnesota Timberwolves'] | got [answered] 'There were 2460 games with more than 50 points in the game, by 30 teams. Most: Atlanta Hawks 82, Boston Celtics 82, Cleveland Cavaliers 82, New Orleans Pelicans'
- 132 (stathead, llm) Teams that led by 35+ points at halftime | expected ['Cleveland Cavaliers', 'Detroit Pistons'] | got [answered] 'There were 47 games with at least 35 point difference in the game, by 20 teams. Most: Golden State Warriors 5, Boston Celtics 4, Houston Rockets 4, Oklahoma Cit'
- 141 (stathead, llm) Most Losses by at least 20 Points in a season | expected ['Washington Wizards'] | got [answered] 'No teams had a game with at least 20 losses in the game in losses. [1]'
- 142 (stathead, llm) Most Overtime Games played in a season | expected ['Miami Heat', 'New York Knicks'] | got [declined] 'This statistic is not recorded in the database.'
- 158 (stathead, rules) James Harden vs. Denver Nuggets | expected ['23.3'] | got [answered] 'James Harden against the Denver Nuggets: 23.2 points, 5.8 rebounds and 9.2 assists in 33.8 minutes over 4 games, shooting 39.4% from the field and 32.4% from th'
- 161 (stathead, llm) Cleveland Cavaliers vs. Detroit Pistons | expected ['3-1'] | got [declined] 'This is outside the 2024-25 regular-season statistics in the database.'
- 162 (stathead, llm) Denver Nuggets vs. Utah Jazz | expected ['4-0'] | got [declined] 'This is outside the 2024-25 regular-season statistics in the database.'
- 163 (stathead, llm) Brooklyn Nets vs. Toronto Raptors | expected ['1-3'] | got [declined] 'This is outside the 2024-25 regular-season statistics in the database.'
- 164 (stathead, llm) Boston Celtics vs. Miami Heat | expected ['3-1'] | got [declined] 'This is outside the 2024-25 regular-season statistics in the database.'
- 167 (stathead, rules) Most consecutive games with a Triple-Double | expected ['Nikola Jokić'] | got [answered] 'Cleveland Cavaliers had the longest winning streak: 16 games, from 5 February 2025 to 14 March 2025. Next: Oklahoma City Thunder 15, Boston Celtics 9, Denver Nu'
- 168 (stathead, rules) Most consecutive home games with a field goal percentage of 50% or higher | expected ['Giannis Antetokounmpo', 'Jalen Duren'] | got [answered] 'Cleveland Cavaliers had the longest winning streak: 16 games, from 5 February 2025 to 14 March 2025. Next: Oklahoma City Thunder 15, Boston Celtics 9, Denver Nu'
- 169 (stathead, rules) Most consecutive games to start a season with at least 1 Block | expected ['Victor Wembanyama'] | got [answered] 'Cleveland Cavaliers had the longest winning streak: 16 games, from 5 February 2025 to 14 March 2025. Next: Oklahoma City Thunder 15, Boston Celtics 9, Denver Nu'
- 171 (stathead, llm) Longest streak of games with at least 120 Points Scored | expected ['Oklahoma City Thunder'] | got [declined] 'This statistic is not recorded in the database.'
- 172 (stathead, llm) Most consecutive home wins by at least 10 Points | expected ['Cleveland Cavaliers'] | got [declined] 'This statistic is not recorded in the database.'
- 174 (stathead, llm) Most consecutive games with at least 20 3-point field goals and 20 free throws made | expected ['Atlanta Hawks', 'Boston Celtics', 'Brooklyn Nets', 'Charlotte Hornets', 'Chicago Bulls'] | got [declined] 'This statistic is not recorded in the database.'
- 177 (stathead, llm) Most Assists in any 5-game span by a teenager | expected ['Bub Carrington'] | got [answered] 'Vlatko Cancar and Precious Achiuwa and Steven Adams and Bam Adebayo and Ochai Agbaji and Santi Aldama and Trey Alexander and Nickeil Alexander-Walker and Grayso'
- 180 (stathead, llm) At least 50 Points and 50 Rebounds in any 2-gam span | expected nobody | got [answered] 'There were 24336 games with at least 50 total points and at least 50 total rebounds, by 429 players. Most: Malik Beasley 82, Harrison Barnes 82, Jaden McDaniels'
- 181 (stathead, llm) Most Wins in first 25 games of a season | expected ['Cleveland Cavaliers'] | got [declined] 'This is outside the 2024-25 regular-season statistics in the database.'
- 183 (stathead, rules) Biggest Point Differential in any 3-game span | expected ['Los Angeles Clippers'] | got [answered] 'Shai Gilgeous-Alexander with 32.7 points per game, the highest. Next: Giannis Antetokounmpo 30.4, Nikola Jokić 29.6, Luka Dončić 28.2, Anthony Edwards 27.6, Jay'
- 185 (stathead, rules) Teams to end the season on a win streak of at least 10 games | expected nobody | got [answered] 'Cleveland Cavaliers had the longest winning streak: 16 games, from 5 February 2025 to 14 March 2025. Next: Oklahoma City Thunder 15, Boston Celtics 9, Denver Nu'
- 190 (stathead, llm) Most Field Goal Attempts in an OT period | expected ['DeMar DeRozan', 'Deni Avdija'] | got [declined] 'This statistic is not recorded in the database.'
- 191 (stathead, llm) Most Dunks made in a season | expected ['Giannis Antetokounmpo'] | got [declined] 'The database holds the 2024-25 regular season only, so careers and other seasons are not in it.'
- 194 (stathead, llm) All Shots Made from 60 ft or further | expected ['Nikola Jokić'] | got [declined] 'This statistic is not recorded in the database.'

Answered although it should be declined:

- 12 (hf, not stored: games started, llm) What is the name and position of the player with the most games started in a season? | [answered] 'Mikal Bridges and Jalen Green and Jaden McDaniels and Bub Carrington and Jarrett Allen and Chris Paul and Malik Beasley and Harrison Barnes and Nickeil Alexande'
- 44 (hf, career, llm) Which player has the most career fouls that played less than 10 seasons? | [answered] 'Jaren Jackson Jr. with 257 total fouls, the highest among players with at least 0 total fouls and less than 10 seasons in the league. Next: Jalen Duren 251, Dil'
- 46 (hf, career, llm) Find the player with the highest assist to turnover ratio who played at least 7 seasons | [answered] 'Tyus Jones with 4.71 assists per turnover, the highest among players with at least 7 seasons in the league. Next: Chris Paul 4.69, Mike Conley 4.25, Kyle Anders'
- 72 (stathead, other seasons, llm) Most seasons with at least 300 Assists by a player 7’0” or taller | [answered] 'No players had a game with at least 300 total assists and at least 7\'0" height. [1]'
- 76 (stathead, not stored: games started, llm) Most players age 35 or older with at least 40 Games Started in a season | [answered] 'There were 1232 games with at least 40 games played and at least 35 age in the season, by 18 players. Most: Chris Paul 82, Brook Lopez 80, James Harden 79, Nico'
- 81 (stathead, career, llm) Teams with the most players with at least 500 career 3-point FG | [answered] 'There were 2460 games with any condition, by 30 teams. Most: Atlanta Hawks 82, Boston Celtics 82, Cleveland Cavaliers 82, New Orleans Pelicans 82, Chicago Bulls'
- 82 (stathead, career, rules) Teams with the most players with at least 50 career Win Shares | [answered] 'Utah Jazz: 17 wins (17-65), the lowest. Next: Washington Wizards 18, Charlotte Hornets 19, New Orleans Pelicans 21, Philadelphia 76ers 24, Brooklyn Nets 26, Tor'
- 94 (stathead, not stored: birthdays, llm) Highest Game Score in a game on the player’s birthday | [answered] 'Giannis Antetokounmpo 54 game score at home against the Detroit Pistons on 13 November 2024, the highest in a game. Next: Nikola Jokić 53 game score at home aga'
- 98 (stathead, not stored: starters, llm) Most Free Throw Attempts by a player that didn’t start the game | [answered] 'Giannis Antetokounmpo 26 free throws attempted at home against the Atlanta Hawks on 4 December 2024, the highest in a game. Next: Nikola Jokić 24 free throws at'
- 107 (stathead, career, rules) Most 3-pt Field Goals made in a player’s first 100 career games | [answered] 'Stephen Curry with 4.4 threes per game in the first 100 games, the highest. Next: Anthony Edwards 4.1, Malik Beasley 3.9, Brandon Miller 3.9, LaMelo Ball 3.8, L'
- 115 (stathead, career, llm) Most games with at least 10 Assists in a player’s first 100 career games | [answered] 'There were 634 games with at least 10 assists in the game, by 112 players. Most: Trae Young 52, Nikola Jokić 40, Tyrese Haliburton 33, Cade Cunningham 31, James'
- 123 (stathead, not stored: starters, llm) Most players with at least 10 Rebounds that didn’t start the game for a team | [answered] 'There were 2168 games with at least 10 rebounds in the game, by 261 players. Most: Ivica Zubac 66, Domantas Sabonis 63, Karl-Anthony Towns 58, Giannis Antetokou'
- 137 (stathead, history, rules) Best Win Percentage in Road Overtime games by a franchise | [answered] '60 games went to overtime. The Miami Heat played the most overtime games: 8. The longest: Sacramento Kings 123-118 Miami Heat on 6 January 2025. [1]'
- 139 (stathead, history, llm) Highest 3-pt FG percentage by a franchise | [answered] 'Milwaukee Bucks with 38.7% three-point percentage, the highest. Next: Cleveland Cavaliers 38.3%, Phoenix Suns 37.8%, Minnesota Timberwolves 37.7%, Denver Nugget'
- 170 (stathead, career, rules) Most consecutive game to start a career with at least 30 Minutes Played | [answered] 'Cleveland Cavaliers had the longest winning streak: 16 games, from 5 February 2025 to 14 March 2025. Next: Oklahoma City Thunder 15, Boston Celtics 9, Denver Nu'
- 178 (stathead, career, llm) Most 3-point Field Goals made in first 10 games with a franchise | [answered] 'Vlatko Cancar and Precious Achiuwa and Steven Adams and Bam Adebayo and Ochai Agbaji and Santi Aldama and Trey Alexander and Nickeil Alexander-Walker and Grayso'
- 186 (stathead, not stored: player points by quarter, llm) Most Points Scored in any single quarter | [answered] "Nikola Jokić 61 points at home against the Minnesota Timberwolves on 1 April 2025, the highest in a game. Next: De'Aaron Fox 60 points at home against the Minne"
- 188 (stathead, not stored: player points by quarter, llm) Most quarters with 20+ points in a single season | [answered] 'There were 26306 games with any condition, by 569 players. Most: Malik Beasley 82, Harrison Barnes 82, Nickeil Alexander-Walker 82, Jalen Green 82, Jaden McDani'
- 192 (stathead, not stored: score at a moment, llm) Most Field Goals made in clutch time (4Q/OT, < 5 minutes left, scoring margin between -5 and +5) in a season | [answered] 'Shai Gilgeous-Alexander with 860 total field goals, the highest. Next: Giannis Antetokounmpo 793, Nikola Jokić 786, Anthony Edwards 721, Cade Cunningham 684. [1'
