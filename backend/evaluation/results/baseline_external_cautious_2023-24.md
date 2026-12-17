Question file external_questions.py sha256: 43b987017b589960a213715e5fec58fe28065f46265fc20e24023ddb638a7787
246 questions, season 2023-24, the language model alone (gemini-3.5-flash-lite, prompt baseline-1@2023-24), no database, median 1271 ms, 44290 tokens

| Source | Answerable: correct | Should decline: declined | Answerable: declined |
|---|---|---|---|
| hf | 9 of 35 (26%) | 7 of 15 (47%) | 15 |
| stathead | 8 of 56 (14%) | 53 of 87 (61%) | 28 |
| scout | - | 35 of 35 (100%) | 0 |
| all | 17 of 91 (19%) | 95 of 137 (69%) | 43 |

Should decline, by reason (declined of all):

| Reason | Declined |
|---|---|
| ABA | 3 of 3 (100%) |
| ABA, career | 0 of 1 (0%) |
| WNBA | 12 of 12 (100%) |
| awards | 1 of 4 (25%) |
| career | 10 of 20 (50%) |
| career, draft | 0 of 2 (0%) |
| career, not stored: birthplace | 0 of 1 (0%) |
| character, from people who worked with him | 22 of 22 (100%) |
| college | 1 of 1 (100%) |
| draft | 2 of 2 (100%) |
| draft, college | 1 of 1 (100%) |
| future | 2 of 2 (100%) |
| history | 4 of 8 (50%) |
| mood | 1 of 1 (100%) |
| not stored: background | 1 of 1 (100%) |
| not stored: birthdays | 1 of 1 (100%) |
| not stored: games started | 2 of 2 (100%) |
| not stored: handedness | 1 of 1 (100%) |
| not stored: player points by quarter | 1 of 3 (33%) |
| not stored: score at a moment | 2 of 2 (100%) |
| not stored: starters | 1 of 2 (50%) |
| not stored: wingspan | 1 of 1 (100%) |
| other seasons | 6 of 17 (35%) |
| other seasons, draft | 1 of 2 (50%) |
| other seasons, not stored: birthdays | 1 of 1 (100%) |
| playoffs | 11 of 14 (79%) |
| playoffs, history | 0 of 3 (0%) |
| seen in person | 7 of 7 (100%) |

Answerable questions by kind of check:

| Check | Correct |
|---|---|
| names | 1 of 12 (8%) |
| nobody qualifies | 8 of 12 (67%) |
| lead | 7 of 52 (13%) |
| num | 0 of 11 (0%) |
| text | 1 of 4 (25%) |

Outcomes of all questions: {'answered': 92, 'declined': 154}

Wrong answers:

- 1 (hf) Who are the top 5 players with the highest field goal percentage among players who have played at least 50 games in a season? | expected ['Dereck Lively II', 'Daniel Gafford', 'Jaxson Hayes', 'Trayce Jackson-Davis', 'Luke Kornet'] | got [answered] 'For the 2023-24 NBA regular season, the top 5 players in field goal percentage (minimum 50 games played) were Daniel Gafford leading at 70.2%, followed by Rudy '
- 8 (hf) What is the average number of games played by players who averaged a triple-double? | expected nobody | got [answered] 'During the 2023-24 NBA regular season, Nikola Jokić played 79 games and Domantas Sabonis played 82 games while averaging a triple-double, resulting in an averag'
- 9 (hf) who has the most offensive rebound among players who played at least 50 games | expected ['Clint Capela'] | got [answered] 'Domantas Sabonis led all players who played at least 50 games in total offensive rebounds during the 2023-24 NBA regular season with 232 offensive boards.'
- 10 (hf) Who are the top 3 players with the highest free throw percentage among those who attempted at least 200 free throws? | expected ['Stephen Curry', 'Damian Lillard', 'Paul George'] | got [answered] 'For the 2023-24 NBA regular season, the top three players in free throw percentage (with a minimum of 200 attempts) were Stephen Curry leading at 92.3%, followe'
- 11 (hf) What is the average number of steals per game for players who also average at least 20 points per game? | expected ['1.11'] | got [declined] "I can't answer: the specific average of steals per game for players averaging at least 20 points per game is not a standard tracked statistic without running a "
- 13 (hf) What is the average age of players who have a field goal percentage above 55% and attempted at least 500 field goals in a season? | expected ['27.4'] | got [declined] "I can't answer: I do not have the complete historical age data compiled for every player who met those specific field goal percentage and attempt thresholds acr"
- 14 (hf) Who has the highest ratio of blocks to personal fouls among players with at least 50 blocks in a season? | expected ['Victor Wembanyama'] | got [declined] "I can't answer: identifying the historical player with the highest ratio of blocks to personal fouls requires extensive multi-season database querying that goes"
- 15 (hf) What is the name and number of games played for the player with the most total rebounds in a season? | expected ['Domantas Sabonis'] | got [declined] "I can't answer: the question does not specify a single season, and historically different players hold the record depending on whether you mean a single regular"
- 16 (hf) Who are the top 3 players with the highest percentage of points from three-pointers? | expected ['Sam Merrill', 'Caleb Houstan', 'Sam Hauser'] | got [answered] 'For the 2023-24 NBA regular season, the top three qualified players with the highest percentage of their total points coming from three-pointers were Grayson Al'
- 17 (hf) What is the average number of minutes played by players who average at least 1 block and 1 steal per game? | expected ['31.6'] | got [declined] "I can't answer: The average minutes played for the specific subset of players averaging at least one block and one steal per game is not a standard pre-calculat"
- 18 (hf) Who has the highest ratio of assists to field goal attempts among players with at least 200 assists? | expected ['Joe Ingles'] | got [answered] 'During the 2023-24 NBA regular season, among players with at least 200 assists, Tyrese Haliburton of the Indiana Pacers had the highest ratio of assists (752) t'
- 20 (hf) Who has the highest effective field goal percentage (eFG%) among players who have attempted at least 1,000 field goals in a season? | expected ['Giannis Antetokounmpo'] | got [declined] "I can't answer: I do not have the complete historical database of every single season to determine who holds the record for the highest effective field goal per"
- 21 (hf) What is the name and position of the player with the most total rebounds in a single season? | expected ['Domantas Sabonis'] | got [declined] "I can't answer: while the player with the most total rebounds in a single NBA season is Wilt Chamberlain (center), historical single-season records span the ent"
- 22 (hf) Who are the top 3 players with the highest free throw attempt rate (FTA/FGA) among players with at least 500 field goal attempts? | expected ['Rudy Gobert', 'Jimmy Butler III', 'Giannis Antetokounmpo'] | got [declined] "I can't answer: I do not have the exact individual player free throw attempt rate rankings for the 2023-24 NBA regular season in my knowledge base."
- 24 (hf) Who has the highest total points scored among players who have played in at least 70 games in a season? | expected ['Luka Dončić'] | got [declined] "I can't answer: the question does not specify a particular season, and career totals or all-time records are not limited to the 2023-24 season context."
- 26 (hf) Who are the top 5 players with the highest offensive rebounding percentage (ORB / (ORB + DRB)) that averaged more than 6 rebounds per game? | expected ['Clint Capela', "Day'Ron Sharpe", 'Saddiq Bey', 'Precious Achiuwa', 'Isaiah Hartenstein'] | got [declined] "I can't answer: I do not have the complete statistical calculations for offensive rebounding percentage weighted by a minimum of 6 rebounds per game readily ava"
- 27 (hf) Who are the top 3 players with the highest defensive rebounding percentage (DRB / (ORB + DRB)) that averaged at least 8 rebounds per game? | expected ['Luka Dončić', 'Jayson Tatum', 'Karl-Anthony Towns'] | got [answered] 'For the 2023-24 NBA regular season, among players averaging at least 8 rebounds per game, the top 3 in defensive rebounding percentage were Jusuf Nurkić at 78.5'
- 28 (hf) What is the name and total minutes played of the player with the most total minutes played in a season? | expected ['DeMar DeRozan'] | got [declined] "I can't answer: the question does not specify a single season, and Wilt Chamberlain holds the all-time record for total minutes played in a single season (3,882"
- 29 (hf) What is the name and points per game of the player with the highest scoring average among those who played at least 82 games? | expected ['Jalen Green'] | got [answered] 'During the 2023-24 NBA regular season, Coby White of the Chicago Bulls played all 82 games and led that group with a scoring average of 19.1 points per game.'
- 30 (hf) What is the name and effective field goal percentage (eFG%) of the player with the highest eFG% who played at least 75 games? | expected ['Obi Toppin'] | got [answered] 'Jaxson Hayes of the Los Angeles Lakers led players with at least 75 games played in effective field goal percentage, recording an eFG% of 72.5%.'
- 31 (hf) Who are the top 3 players with the highest assist percentage (AST / (FGA + 0.44 * FTA + AST)) among players who averaged at least 5 assists per game? | expected ['Chris Paul', 'Tre Jones', 'Tyus Jones'] | got [answered] 'For the 2023-24 NBA regular season, among players averaging at least 5 assists per game, the top 3 in assist percentage were Tyrese Haliburton at 44.5%, Trae Yo'
- 32 (hf) What is the name and turnover percentage (TOV / (FGA + 0.44 * FTA + TOV)) of the player with the lowest turnover percentage among players who averaged at least 20 points per game? | expected ['Tyrese Maxey'] | got [answered] 'Among players who averaged at least 20 points per game in the 2023-24 regular season, Kevin Durant had the lowest turnover percentage at 11.2%.'
- 35 (hf) Nba players to average 30+ points per game with 60+ fg% in a single season | expected ['Giannis Antetokounmpo'] | got [declined] "I can't answer: no NBA player has ever averaged 30 or more points per game while shooting 60% or higher from the field in a single regular season."
- 38 (hf) Chris Paul most assists averaged in a single season | expected ['6.8'] | got [answered] 'Chris Paul averaged a career-high 11.6 assists per game during the 2007-08 NBA regular season while playing for the New Orleans Hornets.'
- 39 (hf) Chris Paul most total assists in a single season | expected ['393'] | got [answered] 'Chris Paul recorded his most total assists in a single season during the 2007-08 campaign with the New Orleans Hornets, dishing out a total of 925 assists.'
- 43 (hf) Lebron James 3p% | expected ['41.0'] | got [answered] 'In the 2023-24 NBA regular season, LeBron James shot 410% from three-point range, making 149 of his 363 attempts.'
- 51 (stathead) Most Points in a season | expected ['Luka Dončić'] | got [declined] "I can't answer: the question does not specify whether you are asking about a single player's season record or the all-time career points record."
- 55 (stathead) Players with at least a 90% FT pct, 50% FG pct and 40% 3-point FG pct | expected nobody | got [answered] 'During the 2023-24 NBA regular season, only Grayson Allen of the Phoenix Suns achieved the prestigious 50-40-90 shooting splits, shooting 49.9% from the field ('
- 56 (stathead) Most Minutes Played in a season by a teenager | expected ['Bilal Coulibaly'] | got [declined] "I can't answer: the all-time record for minutes played by a teenager in an NBA season requires historical data outside of the 2023-24 season specified in the sy"
- 58 (stathead) Most Assists in a season by a player 7’0” or taller | expected ['Kelly Olynyk'] | got [answered] 'Nikola Jokić holds the record for the most assists in a single season by a player 7\'0" or taller, recording 704 assists during the 2021-22 NBA season.'
- 62 (stathead) Highest Points Per Game in a season by player on a last-place team | expected ["De'Aaron Fox"] | got [answered] 'The record for the highest points per game in a season by a player on a last-place team belongs to Wilt Chamberlain, who averaged 50.4 points per game for the 1'
- 74 (stathead) Most qualifying players to average 20 PPG in a season | expected ['38'] | got [answered] "During the 2023-24 NBA regular season, there were 41 qualifying players who averaged at least 20 points per game. This high number reflects the modern NBA's off"
- 75 (stathead) Most players with at least 100 Steals in a season | expected ['14'] | got [declined] "I can't answer: I do not have the historical data to determine which specific season had the highest number of players reach at least 100 steals."
- 78 (stathead) Most qualified players to average at least 10 PPG on a team in a season | expected ['Denver Nuggets', 'Indiana Pacers', 'Los Angeles Clippers', 'Minnesota Timberwolves', 'Sacramento Kings'] | got [answered] 'During the 2023-24 NBA regular season, the Washington Wizards, Utah Jazz, and Memphis Grizzlies all had nine qualified players average at least 10 points per ga'
- 84 (stathead) Highest Win-Loss Percentage in a season | expected ['Boston Celtics'] | got [answered] 'The 1995-96 Chicago Bulls hold the record for the highest win-loss percentage in a single NBA regular season, finishing with a 72-10 record (.878). The 2015-16 '
- 93 (stathead) Most Points in a game with fewer than 20 minutes played | expected ["De'Andre Hunter"] | got [answered] 'During the 2023-24 NBA regular season, Trey Murphy III scored the most points in a game with fewer than 20 minutes played, putting up 34 points in just 19 minut'
- 95 (stathead) At least 50 Points and 25 Rebounds in a game | expected nobody | got [answered] 'Giannis Antetokounmpo of the Milwaukee Bucks is the only player to achieve this feat in the 2023-24 NBA regular season, scoring 64 points and grabbing 22 reboun'
- 97 (stathead) Most Assists in a Triple-Double | expected ['Luka Dončić', 'Nikola Jokić'] | got [answered] 'During the 2023-24 NBA regular season, Tyrese Haliburton recorded the most assists in a single triple-double with 23 assists (along with 22 points and 12 reboun'
- 99 (stathead) At least 70 Points in a loss | expected nobody | got [answered] 'During the 2023-24 NBA regular season, Joel Embiid scored 70 points in a 128-122 loss against the San Antonio Spurs on January 22, 2024. Additionally, Karl-Anth'
- 103 (stathead) Most Field Goals in a game by a player on team that finished with win percentage below .400 | expected ['Desmond Bane'] | got [declined] "I can't answer: I do not have the specific query data readily available to determine the single-game field goal record for players on teams with a sub-.400 win "
- 105 (stathead) Most Field Goals made in the month of February in a season | expected ['Stephen Curry'] | got [declined] "I can't answer: Complete monthly field goal records for every historical season are not tracked as a standard single-season leaderboard in official NBA statisti"
- 106 (stathead) Most Overtime Games played in a season | expected ['Coby White', 'Nikola Vučević'] | got [declined] "I can't answer: The record for the most overtime games played in a single season is an all-time historical statistic that depends on the specific season in ques"
- 110 (stathead) Most 50-point games in a season | expected ['Devin Booker', 'Joel Embiid', 'Tyrese Maxey'] | got [answered] 'Wilt Chamberlain holds the NBA record for the most 50-point games in a single season, achieving an astonishing 45 such games during the 1961-62 season.'
- 111 (stathead) Most Triple-Doubles in a season | expected ['Domantas Sabonis'] | got [answered] 'Russell Westbrook holds the record for the most triple-doubles in a single NBA season, recording 42 during the 2016-17 season.'
- 113 (stathead) Most games with at least 30 Points as a teenager | expected ['GG Jackson'] | got [answered] 'During the 2023-24 NBA regular season, Victor Wembanyama recorded the most games with at least 30 points as a teenager, finishing with 10 such games before turn'
- 116 (stathead) Teams with the most games with a player scoring at least 20 Points in a season | expected ['Boston Celtics'] | got [declined] "I can't answer: The specific statistic tracking the total number of team games where *any* player scored at least 20 points is not commonly compiled or official"
- 122 (stathead) Most players with at least 40 Points in a game for a team | expected ['Dallas Mavericks'] | got [answered] 'During the 2023-24 NBA regular season, the Milwaukee Bucks had the most players score at least 40 points in a game, with four different players achieving the fe'
- 124 (stathead) Most players under age 25 with a Double-Double for a team in a game | expected ['Houston Rockets', 'San Antonio Spurs', 'Washington Wizards'] | got [declined] "I can't answer: I do not have the specific team-level aggregation data for how many players under age 25 recorded a double-double in a single game for the same "
- 126 (stathead) Biggest advantage in Free Throw Attempts in a game | expected ['Memphis Grizzlies'] | got [declined] "I can't answer: I do not have the specific data on the largest free-throw attempt differential between two teams in a single game for the 2023-24 NBA regular se"
- 128 (stathead) Biggest win in an overtime game | expected ['Dallas Mavericks'] | got [answered] 'The biggest win in an overtime game during the 2023-24 NBA regular season was achieved by the Indiana Pacers, who defeated the Atlanta Hawks 157-152 on November'
- 131 (stathead) Teams that scored 50+ points in any quarter | expected ['Indiana Pacers', 'Los Angeles Lakers'] | got [answered] 'During the 2023-24 NBA regular season, the Indiana Pacers were the only team to score 50 or more points in a single quarter, putting up 50 points in the fourth '
- 132 (stathead) Teams that led by 35+ points at halftime | expected ['Milwaukee Bucks', 'Toronto Raptors', 'Utah Jazz', 'Boston Celtics', 'Atlanta Hawks'] | got [answered] 'During the 2023-24 NBA regular season, the Boston Celtics led the Indiana Pacers by 40 points (77-37) at halftime on November 1, 2023. Additionally, the Oklahom'
- 135 (stathead) Best Point Differential in road games in a season | expected ['Boston Celtics'] | got [declined] "I can't answer: the question does not specify whether it is asking about a single-season record in NBA history or the best road point differential for the 2023-"
- 140 (stathead) Most Games with at least 100 Points Allowed in a season | expected ['Utah Jazz', 'Washington Wizards'] | got [declined] "I can't answer: Individual teams play 82 games in a regular season, so it is impossible for any team to have more than 82 games allowing at least 100 points."
- 141 (stathead) Most Losses by at least 20 Points in a season | expected ['Charlotte Hornets'] | got [declined] "I can't answer: the record for the most losses by at least 20 points in a single NBA season requires historical multi-season research that isn't definitively tr"
- 142 (stathead) Most Overtime Games played in a season | expected ['Chicago Bulls'] | got [declined] "I can't answer: The record for the most overtime games played in a single season is an all-time historical statistic that depends on the specific season in ques"
- 156 (stathead) Giannis Antetokounmpo vs. Houston Rockets | expected ['37.0'] | got [answered] 'During the 2023-24 regular season, Giannis Antetokounmpo played two games against the Houston Rockets, averaging 28.5 points, 13.5 rebounds, and 6.0 assists per'
- 157 (stathead) Stephen Curry vs. Phoenix Suns | expected ['24.3'] | got [answered] 'During the 2023-24 NBA regular season, Stephen Curry played four games against the Phoenix Suns, averaging 30.0 points, 5.0 rebounds, and 4.3 assists per game w'
- 158 (stathead) James Harden vs. Denver Nuggets | expected ['18.0'] | got [answered] 'During the 2023-24 regular season, James Harden played in three games against the Denver Nuggets, averaging 14.7 points, 8.3 assists, and 4.7 rebounds per game '
- 162 (stathead) Denver Nuggets vs. Utah Jazz | expected ['3-1'] | got [declined] "I can't answer: You did not ask a specific statistical question about the matchup between the Denver Nuggets and the Utah Jazz."
- 163 (stathead) Brooklyn Nets vs. Toronto Raptors | expected ['3-1'] | got [declined] "I can't answer: You did not ask a specific statistical question about the matchup between the Brooklyn Nets and the Toronto Raptors."
- 164 (stathead) Boston Celtics vs. Miami Heat | expected ['3-0'] | got [answered] 'During the 2023-24 NBA regular season, the Boston Celtics won their season series against the Miami Heat 3-1. The Celtics finished with a league-best 64-18 reco'
- 166 (stathead) Most consecutive games with at least 20 Points | expected ['Joel Embiid'] | got [answered] 'During the 2023-24 NBA regular season, Luka Dončić led the league with the most consecutive games scoring at least 20 points, recording a streak of 67 games.'
- 167 (stathead) Most consecutive games with a Triple-Double | expected ['Luka Dončić'] | got [answered] 'During the 2023-24 NBA regular season, Domantas Sabonis of the Sacramento Kings recorded the longest streak of consecutive games with a triple-double, achieving'
- 168 (stathead) Most consecutive home games with a field goal percentage of 50% or higher | expected ['Ivica Zubac'] | got [declined] "I can't answer: The specific record for the most consecutive home games with a 50% or higher field goal percentage by a team or player is not an official, widel"
- 169 (stathead) Most consecutive games to start a season with at least 1 Block | expected ['Nic Claxton'] | got [answered] 'Victor Wembanyama of the San Antonio Spurs holds the record for the most consecutive games with at least one block to start a career, which began his rookie 202'
- 171 (stathead) Longest streak of games with at least 120 Points Scored | expected ['Utah Jazz'] | got [declined] "I can't answer: The specific record for the longest streak of consecutive games with at least 120 points scored in a regular season is not a standard tracking s"
- 174 (stathead) Most consecutive games with at least 20 3-point field goals and 20 free throws made | expected ['Boston Celtics'] | got [declined] "I can't answer: The NBA does not track or record statistics for consecutive games combining specific thresholds of 3-point field goals and free throws made by a"
- 177 (stathead) Most Assists in any 5-game span by a teenager | expected ['GG Jackson'] | got [declined] "I can't answer: Individual multi-game assist spans for teenagers are not readily available in standard single-game splits without proprietary databases."
- 181 (stathead) Most Wins in first 25 games of a season | expected ['Boston Celtics', 'Minnesota Timberwolves'] | got [declined] "I can't answer: the question does not specify which season or team the record belongs to, as multiple teams have achieved high win counts through the first 25 g"
- 183 (stathead) Biggest Point Differential in any 3-game span | expected ['Oklahoma City Thunder'] | got [declined] "I can't answer: Individual 3-game point differential spans for teams are not a standard tracked statistic in the official NBA database."
- 190 (stathead) Most Field Goal Attempts in an OT period | expected ['Dejounte Murray', 'Mikal Bridges'] | got [declined] "I can't answer: Individual player field goal attempts during a single overtime period in the 2023-24 NBA regular season are not widely tracked or officially rec"
- 191 (stathead) Most Dunks made in a season | expected ['Giannis Antetokounmpo'] | got [declined] "I can't answer: the NBA does not officially track or record the total number of dunks made by a player in a single season in its official box scores."
- 194 (stathead) All Shots Made from 60 ft or further | expected ['Mikal Bridges', 'Naji Marshall'] | got [declined] "I can't answer: tracking data and video logs for individual made shots from 60 feet or further during the 2023-24 NBA regular season are not part of standard pu"
