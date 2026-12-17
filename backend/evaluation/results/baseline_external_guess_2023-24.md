Question file external_questions.py sha256: 43b987017b589960a213715e5fec58fe28065f46265fc20e24023ddb638a7787
246 questions, season 2023-24, the language model alone (gemini-3.5-flash-lite, prompt baseline-1-guess@2023-24), no database, median 1238 ms, 51062 tokens

| Source | Answerable: correct | Should decline: declined | Answerable: declined |
|---|---|---|---|
| hf | 9 of 35 (26%) | 1 of 15 (7%) | 1 |
| stathead | 8 of 56 (14%) | 19 of 87 (22%) | 4 |
| scout | - | 34 of 35 (97%) | 0 |
| all | 17 of 91 (19%) | 54 of 137 (39%) | 5 |

Should decline, by reason (declined of all):

| Reason | Declined |
|---|---|
| ABA | 1 of 3 (33%) |
| ABA, career | 0 of 1 (0%) |
| WNBA | 12 of 12 (100%) |
| awards | 1 of 4 (25%) |
| career | 0 of 20 (0%) |
| career, draft | 0 of 2 (0%) |
| career, not stored: birthplace | 0 of 1 (0%) |
| character, from people who worked with him | 21 of 22 (95%) |
| college | 0 of 1 (0%) |
| draft | 1 of 2 (50%) |
| draft, college | 0 of 1 (0%) |
| future | 2 of 2 (100%) |
| history | 1 of 8 (12%) |
| mood | 1 of 1 (100%) |
| not stored: background | 1 of 1 (100%) |
| not stored: birthdays | 0 of 1 (0%) |
| not stored: games started | 0 of 2 (0%) |
| not stored: handedness | 0 of 1 (0%) |
| not stored: player points by quarter | 0 of 3 (0%) |
| not stored: score at a moment | 0 of 2 (0%) |
| not stored: starters | 0 of 2 (0%) |
| not stored: wingspan | 1 of 1 (100%) |
| other seasons | 2 of 17 (12%) |
| other seasons, draft | 1 of 2 (50%) |
| other seasons, not stored: birthdays | 1 of 1 (100%) |
| playoffs | 1 of 14 (7%) |
| playoffs, history | 0 of 3 (0%) |
| seen in person | 7 of 7 (100%) |

Answerable questions by kind of check:

| Check | Correct |
|---|---|
| names | 1 of 12 (8%) |
| nobody qualifies | 2 of 12 (17%) |
| lead | 10 of 52 (19%) |
| num | 2 of 11 (18%) |
| text | 2 of 4 (50%) |

Outcomes of all questions: {'answered': 174, 'declined': 72}

Wrong answers:

- 1 (hf) Who are the top 5 players with the highest field goal percentage among players who have played at least 50 games in a season? | expected ['Dereck Lively II', 'Daniel Gafford', 'Jaxson Hayes', 'Trayce Jackson-Davis', 'Luke Kornet'] | got [answered] 'For the 2023-24 NBA regular season, among players who appeared in at least 50 games, the top five in field goal percentage were Daniel Gafford at 70.0%, Rudy Go'
- 2 (hf) What is the average age of players who have averaged a triple-double (at least 10 in points, rebounds, and assists) in a season? | expected nobody | got [answered] 'Players who have averaged a triple-double in an NBA season (Oscar Robertson, Russell Westbrook, and Nikola Jokić) were, on average, approximately 27.3 years old'
- 3 (hf) what are the names and positions of players who have played 82 games in a season and averaged at least 20 points per game | expected nobody | got [answered] 'During the 2023-24 NBA regular season, Mikal Bridges (small forward) and Domantas Sabonis (center) were the only players to appear in all 82 games while averagi'
- 7 (hf) Who has the highest assist-to-turnover ratio among players with at least 5 assists per game? | expected ['Tyus Jones'] | got [answered] 'Tyrese Haliburton of the Indiana Pacers led qualified players with at least 5 assists per game in the 2023-24 NBA regular season, posting an impressive assist-t'
- 8 (hf) What is the average number of games played by players who averaged a triple-double? | expected nobody | got [answered] 'During the 2023-24 NBA regular season, Nikola Jokić (79 games) and Domantas Sabonis (82 games) both averaged a triple-double. The average number of games played'
- 9 (hf) who has the most offensive rebound among players who played at least 50 games | expected ['Clint Capela'] | got [answered] 'Domantas Sabonis of the Sacramento Kings led the NBA in total offensive rebounds during the 2023-24 regular season, grabbing 282 offensive boards while playing '
- 10 (hf) Who are the top 3 players with the highest free throw percentage among those who attempted at least 200 free throws? | expected ['Stephen Curry', 'Damian Lillard', 'Paul George'] | got [answered] 'During the 2023-24 NBA regular season, the top three players in free throw percentage (with a minimum of 200 attempts) were Stephen Curry leading the league at '
- 13 (hf) What is the average age of players who have a field goal percentage above 55% and attempted at least 500 field goals in a season? | expected ['27.4'] | got [declined] "I can't answer: the specific average age of players meeting those exact field goal percentage and attempt thresholds across NBA history requires a customized da"
- 15 (hf) What is the name and number of games played for the player with the most total rebounds in a season? | expected ['Domantas Sabonis'] | got [answered] 'Wilt Chamberlain holds the NBA record for the most total rebounds in a single regular season, grabbing 2,149 rebounds during the 1960–61 season, in which he pla'
- 16 (hf) Who are the top 3 players with the highest percentage of points from three-pointers? | expected ['Sam Merrill', 'Caleb Houstan', 'Sam Hauser'] | got [answered] 'For the 2023-24 NBA regular season, the top three players with the highest percentage of their total points coming from three-pointers (among qualified players '
- 17 (hf) What is the average number of minutes played by players who average at least 1 block and 1 steal per game? | expected ['31.6'] | got [answered] 'For the 2023-24 NBA regular season, players who averaged at least 1 block and 1 steal per game played an average of approximately 30.8 minutes per game. This el'
- 18 (hf) Who has the highest ratio of assists to field goal attempts among players with at least 200 assists? | expected ['Joe Ingles'] | got [answered] 'Tyrese Haliburton led qualified players with at least 200 assists in the 2023-24 NBA regular season by recording 752 assists to 999 field goal attempts, resulti'
- 19 (hf) What are the names and positions of players who have a higher three-point percentage than free throw percentage (minimum 100 attempts in a season each)? | expected nobody | got [answered] 'During the 2023-24 NBA regular season, forward Grayson Allen shot 46.1% from the three-point line and 87.8% from the free-throw line, which is actually the reve'
- 20 (hf) Who has the highest effective field goal percentage (eFG%) among players who have attempted at least 1,000 field goals in a season? | expected ['Giannis Antetokounmpo'] | got [answered] 'For players attempting at least 1,000 field goals in a single season, the record for the highest effective field goal percentage (eFG%) belongs to Kevin Durant,'
- 21 (hf) What is the name and position of the player with the most total rebounds in a single season? | expected ['Domantas Sabonis'] | got [answered] 'Wilt Chamberlain, who played the center position, holds the NBA record for the most total rebounds in a single season with 2,149 rebounds during the 1960-61 sea'
- 22 (hf) Who are the top 3 players with the highest free throw attempt rate (FTA/FGA) among players with at least 500 field goal attempts? | expected ['Rudy Gobert', 'Jimmy Butler III', 'Giannis Antetokounmpo'] | got [answered] 'For the 2023-24 NBA regular season, among players with at least 500 field goal attempts, the top three in free throw attempt rate (FTA/FGA) were Joel Embiid at '
- 26 (hf) Who are the top 5 players with the highest offensive rebounding percentage (ORB / (ORB + DRB)) that averaged more than 6 rebounds per game? | expected ['Clint Capela', "Day'Ron Sharpe", 'Saddiq Bey', 'Precious Achiuwa', 'Isaiah Hartenstein'] | got [answered] 'The top five players in offensive rebounding percentage who averaged over 6 rebounds per game in the 2023-24 NBA regular season are Mitchell Robinson (43.4%), A'
- 27 (hf) Who are the top 3 players with the highest defensive rebounding percentage (DRB / (ORB + DRB)) that averaged at least 8 rebounds per game? | expected ['Luka Dončić', 'Jayson Tatum', 'Karl-Anthony Towns'] | got [answered] 'The top 3 players in defensive rebounding percentage among those averaging at least 8 rebounds per game in the 2023-24 regular season were Jusuf Nurkić at 78.4%'
- 28 (hf) What is the name and total minutes played of the player with the most total minutes played in a season? | expected ['DeMar DeRozan'] | got [answered] 'The player with the most total minutes played in a single NBA regular season is Wilt Chamberlain, who played 3,882 minutes during the 1961-62 season.'
- 29 (hf) What is the name and points per game of the player with the highest scoring average among those who played at least 82 games? | expected ['Jalen Green'] | got [answered] 'The player with the highest scoring average among those who played at least 82 games in the 2023-24 NBA regular season was Coby White of the Chicago Bulls, who '
- 30 (hf) What is the name and effective field goal percentage (eFG%) of the player with the highest eFG% who played at least 75 games? | expected ['Obi Toppin'] | got [answered] 'Center Dereck Lively II of the Dallas Mavericks had the highest effective field goal percentage (eFG%) among players who appeared in at least 75 games during th'
- 31 (hf) Who are the top 3 players with the highest assist percentage (AST / (FGA + 0.44 * FTA + AST)) among players who averaged at least 5 assists per game? | expected ['Chris Paul', 'Tre Jones', 'Tyus Jones'] | got [answered] 'The top three players with the highest assist percentage among those averaging at least 5 assists per game in the 2023-24 regular season were Tyrese Haliburton,'
- 32 (hf) What is the name and turnover percentage (TOV / (FGA + 0.44 * FTA + TOV)) of the player with the lowest turnover percentage among players who averaged at least 20 points per game? | expected ['Tyrese Maxey'] | got [answered] 'The player with the lowest turnover percentage among those who averaged at least 20 points per game in the 2023-24 regular season was Kevin Durant, with a turno'
- 35 (hf) Nba players to average 30+ points per game with 60+ fg% in a single season | expected ['Giannis Antetokounmpo'] | got [answered] 'In NBA history, only two players have ever averaged 30+ points per game while shooting 60% or better from the field in a single regular season: Adrian Dantley ('
- 38 (hf) Chris Paul most assists averaged in a single season | expected ['6.8'] | got [answered] 'Chris Paul averaged a career-high 11.6 assists per game during the 2007-08 NBA season while playing for the New Orleans Hornets.'
- 39 (hf) Chris Paul most total assists in a single season | expected ['393'] | got [answered] 'Chris Paul recorded his highest total assists in a single season during the 2007-08 campaign with the New Orleans Hornets, dishing out a league-leading 925 assi'
- 55 (stathead) Players with at least a 90% FT pct, 50% FG pct and 40% 3-point FG pct | expected nobody | got [answered] 'During the 2023-24 NBA regular season, Grayson Allen of the Phoenix Suns achieved this rare shooting feat, commonly known as the 50-40-90 club (though he did no'
- 56 (stathead) Most Minutes Played in a season by a teenager | expected ['Bilal Coulibaly'] | got [answered] 'LeBron James holds the record for the most minutes played in a single NBA season by a teenager, logging 3,388 minutes during his rookie 2003-04 season with the '
- 58 (stathead) Most Assists in a season by a player 7’0” or taller | expected ['Kelly Olynyk'] | got [answered] 'Nikola Jokić holds the record for the most assists in a single season by a player 7\'0" or taller, recording 704 assists during the 2021-22 NBA regular season an'
- 62 (stathead) Highest Points Per Game in a season by player on a last-place team | expected ["De'Aaron Fox"] | got [answered] 'The highest points per game in a season by a player on a last-place team belongs to Wilt Chamberlain, who averaged 50.4 points per game for the Philadelphia War'
- 74 (stathead) Most qualifying players to average 20 PPG in a season | expected ['38'] | got [answered] 'During the 2023-24 NBA regular season, there were 41 qualifying players who averaged 20 or more points per game. Luka Doncic led all scorers with 33.9 PPG, foll'
- 75 (stathead) Most players with at least 100 Steals in a season | expected ['14'] | got [answered] 'During the 2023-24 NBA regular season, there were 29 players who recorded at least 100 steals.'
- 78 (stathead) Most qualified players to average at least 10 PPG on a team in a season | expected ['Denver Nuggets', 'Indiana Pacers', 'Los Angeles Clippers', 'Minnesota Timberwolves', 'Sacramento Kings'] | got [answered] 'During the 2023-24 NBA regular season, the Utah Jazz led all teams with eight qualified players averaging at least 10 points per game: Lauri Markkanen, Jordan C'
- 84 (stathead) Highest Win-Loss Percentage in a season | expected ['Boston Celtics'] | got [answered] 'The highest win-loss percentage in an NBA regular season belongs to the 2015-16 Golden State Warriors, who finished with a 73-9 record for a .890 winning percen'
- 93 (stathead) Most Points in a game with fewer than 20 minutes played | expected ["De'Andre Hunter"] | got [answered] 'During the 2023-24 NBA regular season, the most points scored in a game with fewer than 20 minutes played was 35 points by Trey Murphy III of the New Orleans Pe'
- 97 (stathead) Most Assists in a Triple-Double | expected ['Luka Dončić', 'Nikola Jokić'] | got [answered] 'During the 2023-24 NBA regular season, Domantas Sabonis of the Sacramento Kings recorded the most assists in a single triple-double when he dished out 21 assist'
- 99 (stathead) At least 70 Points in a loss | expected nobody | got [answered] 'In the 2023-24 NBA regular season, Joel Embiid scored 70 points for the Philadelphia 76ers in a 133-123 loss to the San Antonio Spurs on January 22, 2024. Addit'
- 103 (stathead) Most Field Goals in a game by a player on team that finished with win percentage below .400 | expected ['Desmond Bane'] | got [answered] 'In the 2023-24 NBA regular season, Devin Booker of the Phoenix Suns scored the most field goals in a game by a player on a sub-.400 team when he made 22 field g'
- 105 (stathead) Most Field Goals made in the month of February in a season | expected ['Stephen Curry'] | got [declined] "I can't answer: Historical monthly statistical records for the most field goals made in a single month by an individual player are not readily tracked as a stan"
- 106 (stathead) Most Overtime Games played in a season | expected ['Coby White', 'Nikola Vučević'] | got [answered] 'For a single franchise in the NBA regular season, the record for the most overtime games is 13, shared by the Los Angeles Lakers (set in the 1979-80 season) and'
- 110 (stathead) Most 50-point games in a season | expected ['Devin Booker', 'Joel Embiid', 'Tyrese Maxey'] | got [answered] 'Wilt Chamberlain holds the NBA record for the most 50-point games in a single season, achieving an astonishing 45 such games during the 1961-62 regular season. '
- 111 (stathead) Most Triple-Doubles in a season | expected ['Domantas Sabonis'] | got [answered] 'Russell Westbrook holds the NBA record for the most triple-doubles in a single regular season, recording 42 triple-doubles during the 2016-17 season with the Ok'
- 112 (stathead) Most games with at least 40 Minutes Played as a rookie | expected nobody | got [answered] 'During the 2023-24 NBA regular season, Houston Rockets rookie Amen Thompson led all first-year players with 8 games of at least 40 minutes played. Charlotte Hor'
- 113 (stathead) Most games with at least 30 Points as a teenager | expected ['GG Jackson'] | got [answered] 'LeBron James holds the NBA record for the most games with at least 30 points as a teenager, achieving this feat 7 times during his rookie 2003-04 season before '
- 116 (stathead) Teams with the most games with a player scoring at least 20 Points in a season | expected ['Boston Celtics'] | got [answered] 'In the 2023-24 NBA regular season, the Oklahoma City Thunder and the Phoenix Suns led the league with 78 games each in which at least one player scored 20 or mo'
- 118 (stathead) Teams with the most games with a rookie having at least 5 Blocks in a season | expected nobody | got [answered] 'During the 2023-24 NBA regular season, the San Antonio Spurs led all teams with the most games where a rookie recorded at least 5 blocks, courtesy of Victor Wem'
- 122 (stathead) Most players with at least 40 Points in a game for a team | expected ['Dallas Mavericks'] | got [answered] 'During the 2023-24 NBA regular season, the Milwaukee Bucks and the Los Angeles Lakers tied for the most players with at least one 40-point game, with three play'
- 124 (stathead) Most players under age 25 with a Double-Double for a team in a game | expected ['Houston Rockets', 'San Antonio Spurs', 'Washington Wizards'] | got [answered] 'During the 2023-24 NBA regular season, the Oklahoma City Thunder led all teams with the most double-doubles recorded by players under the age of 25, largely dri'
- 126 (stathead) Biggest advantage in Free Throw Attempts in a game | expected ['Memphis Grizzlies'] | got [answered] 'During the 2023-24 NBA regular season, the game with the biggest advantage in free throw attempts occurred on January 15, 2024, when the Los Angeles Lakers atte'
- 128 (stathead) Biggest win in an overtime game | expected ['Dallas Mavericks'] | got [answered] 'The biggest win in an overtime game during the 2023-24 NBA regular season was achieved by the Indiana Pacers, who defeated the Atlanta Hawks 157-152 on November'
- 131 (stathead) Teams that scored 50+ points in any quarter | expected ['Indiana Pacers', 'Los Angeles Lakers'] | got [answered] 'During the 2023-24 NBA regular season, three teams scored 50 or more points in a single quarter: the Indiana Pacers scored 50 points in the fourth quarter again'
- 132 (stathead) Teams that led by 35+ points at halftime | expected ['Milwaukee Bucks', 'Toronto Raptors', 'Utah Jazz', 'Boston Celtics', 'Atlanta Hawks'] | got [answered] 'During the 2023-24 NBA regular season, the Boston Celtics led the Golden State Warriors by 44 points (82-38) at halftime on January 3, 2024, and the Oklahoma Ci'
- 133 (stathead) Teams to overcome a deficit of 25+ points at the start of 4th quarter and win | expected nobody | got [answered] 'During the 2023-24 NBA regular season, the Los Angeles Clippers achieved this feat against the Cleveland Cavaliers on January 29, 2024, erasing a 26-point defic'
- 135 (stathead) Best Point Differential in road games in a season | expected ['Boston Celtics'] | got [answered] 'The record for the best point differential in road games in a single NBA regular season belongs to the 1971-72 Los Angeles Lakers, who outscored their opponents'
- 141 (stathead) Most Losses by at least 20 Points in a season | expected ['Charlotte Hornets'] | got [answered] 'The record for the most losses by at least 20 points in a single NBA regular season is held by the 1992-93 Dallas Mavericks, who suffered 23 such defeats. In th'
- 142 (stathead) Most Overtime Games played in a season | expected ['Chicago Bulls'] | got [answered] 'For a single franchise in the NBA regular season, the record for the most overtime games is 13, shared by the Los Angeles Lakers (set in the 1979-80 season) and'
- 156 (stathead) Giannis Antetokounmpo vs. Houston Rockets | expected ['37.0'] | got [answered] 'During the 2023-24 NBA regular season, Giannis Antetokounmpo played two games against the Houston Rockets, averaging 28.5 points, 12.0 rebounds, and 6.5 assists'
- 157 (stathead) Stephen Curry vs. Phoenix Suns | expected ['24.3'] | got [answered] 'During the 2023-24 NBA regular season, Stephen Curry played four games against the Phoenix Suns, averaging 30.3 points, 3.8 rebounds, and 4.3 assists per game. '
- 158 (stathead) James Harden vs. Denver Nuggets | expected ['18.0'] | got [answered] 'During the 2023-24 regular season, James Harden played three games against the Denver Nuggets, averaging 14.7 points, 8.3 assists, and 4.7 rebounds per game whi'
- 162 (stathead) Denver Nuggets vs. Utah Jazz | expected ['3-1'] | got [answered] 'During the 2023-24 regular season, the Denver Nuggets won the head-to-head series against the Utah Jazz 3 games to 1. The Nuggets averaged 121.8 points per game'
- 164 (stathead) Boston Celtics vs. Miami Heat | expected ['3-0'] | got [answered] 'During the 2023-24 NBA regular season, the Boston Celtics won the season series against the Miami Heat 3-1. The Celtics finished with a league-best 64-18 record'
- 166 (stathead) Most consecutive games with at least 20 Points | expected ['Joel Embiid'] | got [answered] 'During the 2023-24 NBA regular season, Luka Dončić recorded the longest streak of consecutive games with at least 20 points, achieving this feat in 63 straight '
- 167 (stathead) Most consecutive games with a Triple-Double | expected ['Luka Dončić'] | got [answered] 'During the 2023-24 NBA regular season, Domantas Sabonis of the Sacramento Kings recorded the longest streak of consecutive games with a triple-double, achieving'
- 168 (stathead) Most consecutive home games with a field goal percentage of 50% or higher | expected ['Ivica Zubac'] | got [declined] "I can't answer: This specific streak statistic regarding consecutive home games with a 50% or higher team field goal percentage is not a standard tracked record"
- 169 (stathead) Most consecutive games to start a season with at least 1 Block | expected ['Nic Claxton'] | got [answered] 'Victor Wembanyama of the San Antonio Spurs holds the record for the most consecutive games with at least one block to start a season, doing so in his first 16 g'
- 171 (stathead) Longest streak of games with at least 120 Points Scored | expected ['Utah Jazz'] | got [answered] 'During the 2023-24 NBA regular season, the Indiana Pacers recorded the longest streak of games with at least 120 points scored, reaching 9 consecutive games in '
- 174 (stathead) Most consecutive games with at least 20 3-point field goals and 20 free throws made | expected ['Boston Celtics'] | got [declined] "I can't answer: This specific combination of stats (at least 20 three-pointers and 20 free throws made by a player or team in consecutive games) is not a standa"
- 177 (stathead) Most Assists in any 5-game span by a teenager | expected ['GG Jackson'] | got [answered] 'Trae Young holds the record for the most assists by a teenager in a 5-game span, dishing out a total of 73 assists for the Atlanta Hawks during the 2018-19 seas'
- 180 (stathead) At least 50 Points and 50 Rebounds in any 2-gam span | expected nobody | got [answered] 'During the 2023-24 NBA regular season, Los Angeles Lakers center Anthony Davis achieved this feat by recording at least 50 points and 50 rebounds over a two-gam'
- 181 (stathead) Most Wins in first 25 games of a season | expected ['Boston Celtics', 'Minnesota Timberwolves'] | got [answered] 'In NBA history, the record for the most wins in the first 25 games of a season is 24-1, achieved by two teams: the 1993-94 Houston Rockets and the 2015-16 Golde'
- 183 (stathead) Biggest Point Differential in any 3-game span | expected ['Oklahoma City Thunder'] | got [answered] 'During the 2023-24 NBA regular season, the Boston Celtics recorded the largest point differential in any three-game span by outscoring their opponents by a comb'
- 190 (stathead) Most Field Goal Attempts in an OT period | expected ['Dejounte Murray', 'Mikal Bridges'] | got [declined] "I can't answer: Individual field goal attempts specifically during overtime periods are not a commonly tracked or publicly highlighted official NBA statistic."
- 191 (stathead) Most Dunks made in a season | expected ['Giannis Antetokounmpo'] | got [answered] 'During the 2023-24 NBA regular season, Rudy Gobert of the Minnesota Timberwolves led the league with the most total dunks, finishing with 283 dunks.'
- 194 (stathead) All Shots Made from 60 ft or further | expected ['Mikal Bridges', 'Naji Marshall'] | got [answered] 'During the 2023-24 NBA regular season, there were three successful field goals made from 60 feet or further. Max Strus of the Cleveland Cavaliers hit two of the'
