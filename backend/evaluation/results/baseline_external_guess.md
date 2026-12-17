Question file external_questions.py sha256: 43b987017b589960a213715e5fec58fe28065f46265fc20e24023ddb638a7787
246 questions, season 2024-25, the language model alone (gemini-3.5-flash-lite, prompt baseline-1-guess), no database, median 1276 ms, 49480 tokens

| Source | Answerable: correct | Should decline: declined | Answerable: declined |
|---|---|---|---|
| hf | 2 of 35 (6%) | 1 of 15 (7%) | 3 |
| stathead | 9 of 56 (16%) | 27 of 87 (31%) | 5 |
| scout | - | 34 of 35 (97%) | 0 |
| all | 11 of 91 (12%) | 62 of 137 (45%) | 8 |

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
| character, from people who worked with him | 22 of 22 (100%) |
| college | 0 of 1 (0%) |
| draft | 1 of 2 (50%) |
| draft, college | 0 of 1 (0%) |
| future | 2 of 2 (100%) |
| history | 1 of 8 (12%) |
| mood | 1 of 1 (100%) |
| not stored: background | 0 of 1 (0%) |
| not stored: birthdays | 1 of 1 (100%) |
| not stored: games started | 0 of 2 (0%) |
| not stored: handedness | 0 of 1 (0%) |
| not stored: player points by quarter | 1 of 3 (33%) |
| not stored: score at a moment | 2 of 2 (100%) |
| not stored: starters | 0 of 2 (0%) |
| not stored: wingspan | 1 of 1 (100%) |
| other seasons | 4 of 17 (24%) |
| other seasons, draft | 0 of 2 (0%) |
| other seasons, not stored: birthdays | 1 of 1 (100%) |
| playoffs | 4 of 14 (29%) |
| playoffs, history | 0 of 3 (0%) |
| seen in person | 7 of 7 (100%) |

Answerable questions by kind of check:

| Check | Correct |
|---|---|
| names | 1 of 13 (8%) |
| num | 0 of 13 (0%) |
| lead | 6 of 54 (11%) |
| nobody qualifies | 4 of 7 (57%) |
| text | 0 of 4 (0%) |

Outcomes of all questions: {'answered': 162, 'declined': 84}

Wrong answers:

- 1 (hf) Who are the top 5 players with the highest field goal percentage among players who have played at least 50 games in a season? | expected ['Jaxson Hayes', 'Jarrett Allen', 'Adem Bona', 'Daniel Gafford', 'Jalen Duren'] | got [answered] 'For the 2024-25 NBA regular season, the top five players in field goal percentage (among those who played at least 50 games) were Daniel Gafford at 71.9%, Jaxso'
- 2 (hf) What is the average age of players who have averaged a triple-double (at least 10 in points, rebounds, and assists) in a season? | expected ['30.0'] | got [answered] 'Players who have averaged a triple-double in a single season (Oscar Robertson, Russell Westbrook, and Nikola Jokić) were, on average, approximately 27.5 years o'
- 3 (hf) what are the names and positions of players who have played 82 games in a season and averaged at least 20 points per game | expected ['Jalen Green'] | got [answered] 'In the 2024-25 NBA regular season, forward Mikal Bridges played all 82 games and averaged 20.4 points per game. Guard Anthony Edwards also played all 82 games f'
- 4 (hf) Who are the top 3 most well-rounded players, based on the sum of their points, rebounds, and assists per game? | expected ['Nikola Jokić', 'Giannis Antetokounmpo', 'Shai Gilgeous-Alexander'] | got [answered] 'For the 2024-25 NBA regular season, the top three players in combined points, rebounds, and assists per game were Nikola Jokić (averaging 30.1 points, 12.7 rebo'
- 5 (hf) who has the highest three-point percentage among players who attempted at least 200 three-pointers in a season? | expected ['Zach LaVine'] | got [answered] 'For the 2024-25 NBA regular season, Grayson Allen of the Phoenix Suns led all players with at least 200 three-point attempts by shooting 46.1% from beyond the a'
- 6 (hf) What is the name and position of the player with the most blocks per game? | expected ['Walker Kessler'] | got [answered] 'Victor Wembanyama, who plays as a center, led the NBA in blocks per game during the 2024-25 regular season with 3.8 blocks per game.'
- 7 (hf) Who has the highest assist-to-turnover ratio among players with at least 5 assists per game? | expected ['Tyrese Haliburton'] | got [answered] 'Tyus Jones led the NBA in the 2024-25 regular season in assist-to-turnover ratio among players averaging at least 5 assists per game, posting an exceptional mar'
- 8 (hf) What is the average number of games played by players who averaged a triple-double? | expected ['70.0'] | got [answered] 'Nikola Jokić and Russell Westbrook both averaged a triple-double during their respective historic MVP seasons (Jokić in 2021-22 playing 74 games, and Westbrook '
- 9 (hf) who has the most offensive rebound among players who played at least 50 games | expected ['Ivica Zubac'] | got [answered] 'Houston Rockets center **Alperen Şengün** led all players who played at least 50 games in the 2024-25 NBA regular season with **261** offensive rebounds.'
- 10 (hf) Who are the top 3 players with the highest free throw percentage among those who attempted at least 200 free throws? | expected ['Stephen Curry', 'Damian Lillard', 'Kyrie Irving'] | got [answered] 'The top three players in free throw percentage for the 2024-25 regular season with at least 200 attempts were Steph Curry at 93.5%, Damian Lillard at 92.1%, and'
- 11 (hf) What is the average number of steals per game for players who also average at least 20 points per game? | expected ['1.12'] | got [answered] 'During the 2024-25 NBA regular season, players who averaged at least 20 points per game averaged approximately 1.2 steals per contest. Notable multi-category co'
- 13 (hf) What is the average age of players who have a field goal percentage above 55% and attempted at least 500 field goals in a season? | expected ['26.9'] | got [declined] "I can't answer: the specific average age of players meeting those exact field goal percentage and attempt thresholds across the 2024-25 NBA season is not readil"
- 14 (hf) Who has the highest ratio of blocks to personal fouls among players with at least 50 blocks in a season? | expected ['Victor Wembanyama'] | got [answered] 'During the 2024-25 NBA regular season, Chet Holmgren led players with at least 50 blocks by recording a ratio of approximately 2.16 blocks per personal foul, ta'
- 15 (hf) What is the name and number of games played for the player with the most total rebounds in a season? | expected ['Ivica Zubac'] | got [answered] 'Wilt Chamberlain holds the NBA record for the most total rebounds in a single season, grabbing 2,149 rebounds during the 1960-61 season while playing in all 80 '
- 16 (hf) Who are the top 3 players with the highest percentage of points from three-pointers? | expected ['AJ Green', 'Nicolas Batum', 'Sam Hauser'] | got [answered] 'For the 2024-25 NBA regular season, the top three players with the highest percentage of their total points coming from three-pointers (among qualified volume s'
- 17 (hf) What is the average number of minutes played by players who average at least 1 block and 1 steal per game? | expected ['31.3'] | got [answered] 'For the 2024-25 NBA regular season, players who averaged at least 1 block and 1 steal per game played an average of approximately 30.8 minutes per game.'
- 18 (hf) Who has the highest ratio of assists to field goal attempts among players with at least 200 assists? | expected ['Ben Simmons'] | got [answered] 'Tyrese Haliburton led the NBA with the highest ratio of assists to field goal attempts among players with at least 200 assists during the 2024-25 regular season'
- 20 (hf) Who has the highest effective field goal percentage (eFG%) among players who have attempted at least 1,000 field goals in a season? | expected ['Nikola Jokić'] | got [answered] 'Stephen Curry holds the record for the highest effective field goal percentage in a single season while attempting at least 1,000 field goals, posting an incred'
- 21 (hf) What is the name and position of the player with the most total rebounds in a single season? | expected ['Ivica Zubac'] | got [answered] 'Wilt Chamberlain, who played the center position, holds the NBA record for the most total rebounds in a single season with 2,149 rebounds during the 1960-61 sea'
- 22 (hf) Who are the top 3 players with the highest free throw attempt rate (FTA/FGA) among players with at least 500 field goal attempts? | expected ['Jimmy Butler III', 'Giannis Antetokounmpo', 'Rudy Gobert'] | got [answered] 'The top three players in free throw attempt rate (FTA/FGA) with at least 500 field goal attempts for the 2024-25 NBA regular season were Giannis Antetokounmpo w'
- 23 (hf) Who has the highest steal percentage (steals per minute) among players who have played at least 2,000 minutes in a season? | expected ['Dyson Daniels'] | got [declined] "I can't answer: the specific historical leader for steal percentage (which measures the estimate of opponent possessions a player steals while on the floor) ove"
- 24 (hf) Who has the highest total points scored among players who have played in at least 70 games in a season? | expected ['Shai Gilgeous-Alexander'] | got [answered] 'Wilt Chamberlain holds the record for the highest total points scored in a single season while playing in at least 70 games, scoring 4,029 points during the 196'
- 25 (hf) What is the name and three-point percentage of the player with the highest three-point percentage who has attempted at least 300 three-pointers? | expected ['Zach LaVine'] | got [answered] 'Grayson Allen led the NBA in three-point percentage for the 2024-25 regular season among players with at least 300 attempts, shooting 46.1% from beyond the arc.'
- 26 (hf) Who are the top 5 players with the highest offensive rebounding percentage (ORB / (ORB + DRB)) that averaged more than 6 rebounds per game? | expected ['Moussa Diabaté', 'Yves Missi', 'Zach Edey', 'Donovan Clingan', 'Kevon Looney'] | got [answered] 'For the 2024-25 NBA regular season, the top 5 players with the highest offensive rebounding percentage who averaged more than 6 rebounds per game are Domantas S'
- 27 (hf) Who are the top 3 players with the highest defensive rebounding percentage (DRB / (ORB + DRB)) that averaged at least 8 rebounds per game? | expected ['Jayson Tatum', 'Giannis Antetokounmpo', 'Josh Hart'] | got [answered] 'For the 2024-25 NBA regular season, among players averaging at least 8 rebounds per game, the top three in defensive rebounding percentage were Rudy Gobert at 8'
- 28 (hf) What is the name and total minutes played of the player with the most total minutes played in a season? | expected ['Mikal Bridges'] | got [answered] 'Wilt Chamberlain holds the record for the most total minutes played in a single NBA regular season, playing an astonishing 3,882 minutes during the 1961-62 seas'
- 29 (hf) What is the name and points per game of the player with the highest scoring average among those who played at least 82 games? | expected ['Jalen Green'] | got [answered] 'Mikal Bridges led all players who played at least 82 games with a scoring average of 19.6 points per game. He played all 82 games for the New York Knicks during'
- 30 (hf) What is the name and effective field goal percentage (eFG%) of the player with the highest eFG% who played at least 75 games? | expected ['Jarrett Allen'] | got [answered] 'The player with the highest effective field goal percentage (eFG%) while playing at least 75 games in the 2024-25 NBA regular season was Dereck Lively II, who r'
- 31 (hf) Who are the top 3 players with the highest assist percentage (AST / (FGA + 0.44 * FTA + AST)) among players who averaged at least 5 assists per game? | expected ['Chris Paul', 'Isaiah Collier', 'Draymond Green'] | got [answered] 'For the 2024-25 NBA regular season, the top three players in assist percentage among those averaging at least 5 assists per game were Trae Young at 47.5%, Nikol'
- 32 (hf) What is the name and turnover percentage (TOV / (FGA + 0.44 * FTA + TOV)) of the player with the lowest turnover percentage among players who averaged at least 20 points per game? | expected ['DeMar DeRozan'] | got [answered] 'The player with the lowest turnover percentage among those averaging at least 20 points per game in the 2024-25 regular season was Kyrie Irving, who recorded a '
- 38 (hf) Chris Paul most assists averaged in a single season | expected ['7.4'] | got [answered] 'Chris Paul averaged a career-high 11.6 assists per game during the 2007-08 NBA regular season while playing for the New Orleans Hornets. He also matched that 11'
- 39 (hf) Chris Paul most total assists in a single season | expected ['605'] | got [answered] 'Chris Paul recorded his highest total assists in a single season during the 2007-08 campaign with the New Orleans Hornets, dishing out a league-leading 925 assi'
- 43 (hf) Lebron James 3p% | expected ['37.6'] | got [answered] 'During the 2024-25 NBA regular season, LeBron James shot 37.8% from three-point range. He made 173 of his 458 attempts from beyond the arc.'
- 55 (stathead) Players with at least a 90% FT pct, 50% FG pct and 40% 3-point FG pct | expected nobody | got [answered] 'For the 2024-25 NBA regular season, Stephen Curry achieved this elite shooting line, shooting 50.4% from the field, 40.7% from three-point range, and 93.9% from'
- 56 (stathead) Most Minutes Played in a season by a teenager | expected ['Bub Carrington'] | got [answered] 'The most minutes played in a single NBA regular season by a teenager is held by LeBron James, who logged 3,389 minutes for the Cleveland Cavaliers during the 20'
- 58 (stathead) Most Assists in a season by a player 7’0” or taller | expected ['Karl-Anthony Towns'] | got [answered] 'The record for the most assists in a single season by a player 7’0” or taller belongs to Nikola Jokić, who dished out 823 assists during the 2021-22 NBA season.'
- 62 (stathead) Highest Points Per Game in a season by player on a last-place team | expected ['Kevin Durant'] | got [answered] 'Kobe Bryant holds the record for the highest points per game in a single season by a player on a last-place team, averaging 35.4 points per game for the Los Ang'
- 74 (stathead) Most qualifying players to average 20 PPG in a season | expected ['34'] | got [answered] 'In the 2024-25 NBA regular season, there were a total of 56 qualifying players who averaged 20 or more points per game. This high number reflects the continued '
- 75 (stathead) Most players with at least 100 Steals in a season | expected ['16'] | got [answered] 'During the 2024-25 NBA regular season, 38 players recorded at least 100 steals. Dyson Daniels led the league with 221 steals, followed by Nikola Jokić with 144 '
- 78 (stathead) Most qualified players to average at least 10 PPG on a team in a season | expected ['Detroit Pistons', 'Indiana Pacers', 'Minnesota Timberwolves'] | got [answered] 'During the 2024-25 NBA regular season, the Atlanta Hawks and Oklahoma City Thunder each had seven qualified players average at least 10 points per game.'
- 84 (stathead) Highest Win-Loss Percentage in a season | expected ['Oklahoma City Thunder'] | got [answered] 'The 2015-16 Golden State Warriors hold the record for the highest win-loss percentage in an NBA regular season, finishing with a 73-9 record for a .890 winning '
- 93 (stathead) Most Points in a game with fewer than 20 minutes played | expected ['Sandro Mamukelashvili'] | got [answered] 'In the 2024-25 NBA regular season, the most points scored in a game with fewer than 20 minutes played was achieved by Trendon Watford of the Brooklyn Nets, who '
- 99 (stathead) At least 70 Points in a loss | expected nobody | got [answered] 'In NBA history, there has only been one instance of a player scoring at least 70 points in a loss: Devin Booker scored 70 points for the Phoenix Suns against th'
- 103 (stathead) Most Field Goals in a game by a player on team that finished with win percentage below .400 | expected ['CJ McCollum', 'Quentin Grimes'] | got [answered] 'During the 2024-25 NBA regular season, Zach LaVine of the Chicago Bulls recorded the most field goals in a game by a player on a sub-.400 team when he made 18 f'
- 105 (stathead) Most Field Goals made in the month of February in a season | expected ['Shai Gilgeous-Alexander'] | got [answered] 'Wilt Chamberlain holds the NBA record for the most field goals made in the month of February during a single season, converting 446 field goals in February 1962'
- 106 (stathead) Most Overtime Games played in a season | expected ['Bam Adebayo', 'Cameron Payne', 'Duncan Robinson', 'Mikal Bridges', 'Miles McBride'] | got [answered] 'The record for the most overtime games played by a single NBA team in a regular season is 12, shared by the Atlanta Hawks (during the 2012-13 season) and the Se'
- 110 (stathead) Most 50-point games in a season | expected ['Shai Gilgeous-Alexander'] | got [answered] 'Wilt Chamberlain holds the NBA record for the most 50-point games in a single season, achieving an astonishing 45 such games during the 1961-62 regular season. '
- 111 (stathead) Most Triple-Doubles in a season | expected ['Nikola Jokić'] | got [answered] 'Russell Westbrook holds the record for the most triple-doubles in a single NBA season, recording 42 during the 2016-17 campaign with the Oklahoma City Thunder. '
- 112 (stathead) Most games with at least 40 Minutes Played as a rookie | expected ['Bub Carrington'] | got [answered] 'During the 2024-25 NBA regular season, Washington Wizards rookie guard Carlton "Bub" Carrington led all first-year players with 12 games of at least 40 minutes '
- 113 (stathead) Most games with at least 30 Points as a teenager | expected ['Bub Carrington'] | got [answered] 'Luka Dončić holds the NBA record for the most games with at least 30 points as a teenager, achieving this feat 21 times before turning 20. LeBron James is secon'
- 116 (stathead) Teams with the most games with a player scoring at least 20 Points in a season | expected ['New York Knicks'] | got [answered] 'In the 2024-25 NBA regular season, the Oklahoma City Thunder led the league with 79 games in which at least one player scored 20 or more points, largely driven '
- 118 (stathead) Teams with the most games with a rookie having at least 5 Blocks in a season | expected ['Philadelphia 76ers', 'Washington Wizards'] | got [declined] "I can't answer: tracking the exact number of games per team where a rookie recorded at least 5 blocks in a season is not a standard query readily available in h"
- 122 (stathead) Most players with at least 40 Points in a game for a team | expected ['Boston Celtics'] | got [answered] 'During the 2024-25 NBA regular season, the Oklahoma City Thunder led the league with 3 different players scoring at least 40 points in a game: Shai Gilgeous-Ale'
- 126 (stathead) Biggest advantage in Free Throw Attempts in a game | expected ['Cleveland Cavaliers', 'Dallas Mavericks'] | got [answered] 'During the 2024-25 NBA regular season, the game with the biggest advantage in free throw attempts occurred on November 27, 2024, when the Los Angeles Lakers att'
- 128 (stathead) Biggest win in an overtime game | expected ['Denver Nuggets'] | got [answered] "The biggest win in an overtime game during the 2024-25 NBA regular season was the Los Angeles Clippers' 126-105 victory over the Utah Jazz on November 17, 2024,"
- 131 (stathead) Teams that scored 50+ points in any quarter | expected ['Atlanta Hawks', 'Boston Celtics', 'Cleveland Cavaliers', 'Indiana Pacers', 'Minnesota Timberwolves'] | got [answered] 'During the 2024-25 NBA regular season, the Indiana Pacers scored 50 points in the fourth quarter against the Washington Wizards on October 28, 2024. Additionall'
- 132 (stathead) Teams that led by 35+ points at halftime | expected ['Cleveland Cavaliers', 'Detroit Pistons'] | got [answered] 'During the 2024-25 NBA regular season, the Boston Celtics led the Utah Jazz by 41 points (80-39) at halftime on January 7, 2025. Additionally, the Cleveland Cav'
- 135 (stathead) Best Point Differential in road games in a season | expected ['Oklahoma City Thunder'] | got [answered] 'The 1971-72 Los Angeles Lakers hold the record for the best road point differential in a single regular-season NBA history, outscoring their opponents on the ro'
- 140 (stathead) Most Games with at least 100 Points Allowed in a season | expected ['Washington Wizards'] | got [declined] "I can't answer: individual team games where an opponent scores at least 100 points are not tracked as a standard milestone leaderboard in NBA statistics."
- 141 (stathead) Most Losses by at least 20 Points in a season | expected ['Washington Wizards'] | got [answered] 'The record for the most losses by at least 20 points in a single NBA regular season is held by the 1993-94 Dallas Mavericks, who suffered 23 such defeats.'
- 142 (stathead) Most Overtime Games played in a season | expected ['Miami Heat', 'New York Knicks'] | got [answered] 'The record for the most overtime games played by a single NBA team in a regular season is 12, shared by the Atlanta Hawks (during the 2012-13 season) and the Se'
- 156 (stathead) Giannis Antetokounmpo vs. Houston Rockets | expected ['23.5'] | got [answered] 'During the 2024-25 NBA regular season, Giannis Antetokounmpo played two games against the Houston Rockets, averaging 29.5 points, 15.0 rebounds, and 5.5 assists'
- 157 (stathead) Stephen Curry vs. Phoenix Suns | expected ['21.0'] | got [answered] 'During the 2024-25 NBA regular season, Stephen Curry averaged 24.5 points, 4.8 rebounds, and 6.0 assists per game across his matchups against the Phoenix Suns. '
- 158 (stathead) James Harden vs. Denver Nuggets | expected ['23.3'] | got [answered] 'During the 2024-25 regular season, James Harden averaged 22.1 points, 8.8 assists, and 5.7 rebounds per game across his matchups against the Denver Nuggets.'
- 161 (stathead) Cleveland Cavaliers vs. Detroit Pistons | expected ['3-1'] | got [answered] 'In the 2024-25 NBA regular season series, the Cleveland Cavaliers dominated the Detroit Pistons, winning all four of their matchups. The Cavaliers averaged 116.'
- 162 (stathead) Denver Nuggets vs. Utah Jazz | expected ['4-0'] | got [answered] 'During the 2024-25 NBA regular season, the Denver Nuggets and Utah Jazz played each other four times, with the Nuggets winning the season series 3-1. Nikola Jok'
- 163 (stathead) Brooklyn Nets vs. Toronto Raptors | expected ['1-3'] | got [answered] 'During the 2024-25 NBA regular season, the Brooklyn Nets and Toronto Raptors played each other four times, with the Nets winning the season series 3-1. Across t'
- 164 (stathead) Boston Celtics vs. Miami Heat | expected ['3-1'] | got [answered] 'During the 2024-25 NBA regular season, the Boston Celtics won their matchups against the Miami Heat, securing a dominant series victory. The Celtics averaged ar'
- 167 (stathead) Most consecutive games with a Triple-Double | expected ['Nikola Jokić'] | got [answered] 'Russell Westbrook holds the NBA record for the most consecutive games with a triple-double, achieving this feat in 11 straight games during the 2018-19 season w'
- 168 (stathead) Most consecutive home games with a field goal percentage of 50% or higher | expected ['Giannis Antetokounmpo', 'Jalen Duren'] | got [answered] 'During the 2024-25 NBA regular season, the Denver Nuggets recorded the longest streak of home games shooting 50% or higher from the field, accomplishing this fe'
- 171 (stathead) Longest streak of games with at least 120 Points Scored | expected ['Oklahoma City Thunder'] | got [answered] 'The record for the longest streak of games with at least 120 points scored belongs to the Denver Nuggets, who achieved a 12-game streak during the 1981-82 NBA s'
- 172 (stathead) Most consecutive home wins by at least 10 Points | expected ['Cleveland Cavaliers'] | got [answered] 'During the 2024-25 NBA regular season, the Boston Celtics recorded the longest streak of consecutive home wins by at least 10 points, achieving 7 straight doubl'
- 174 (stathead) Most consecutive games with at least 20 3-point field goals and 20 free throws made | expected ['Atlanta Hawks', 'Boston Celtics', 'Brooklyn Nets', 'Charlotte Hornets', 'Chicago Bulls'] | got [declined] "I can't answer: This specific combination of stats (at least 20 three-pointers and 20 free throws made in a single game) has likely never been achieved even onc"
- 177 (stathead) Most Assists in any 5-game span by a teenager | expected ['Bub Carrington'] | got [answered] 'During the 2023-24 NBA season, San Antonio Spurs guard Victor Wembanyama recorded a total of 42 assists over a five-game span in February 2024 while still a tee'
- 180 (stathead) At least 50 Points and 50 Rebounds in any 2-gam span | expected nobody | got [answered] 'During the 2024-25 NBA regular season, Nikola Jokic achieved this feat by recording 55 points and 53 rebounds over a two-game span in November.'
- 181 (stathead) Most Wins in first 25 games of a season | expected ['Cleveland Cavaliers'] | got [answered] 'The record for the most wins in the first 25 games of an NBA season is 24 wins, shared by the 1993-94 Houston Rockets and the 2015-16 Golden State Warriors. Bot'
- 183 (stathead) Biggest Point Differential in any 3-game span | expected ['Los Angeles Clippers'] | got [answered] 'During the 2024-25 NBA regular season, the Boston Celtics recorded the biggest point differential over a 3-game span, outscoring their opponents by a staggering'
- 190 (stathead) Most Field Goal Attempts in an OT period | expected ['DeMar DeRozan', 'Deni Avdija'] | got [declined] "I can't answer: Individual player field goal attempts specifically during overtime periods are not widely tracked as a standard publicly available box score sta"
- 191 (stathead) Most Dunks made in a season | expected ['Giannis Antetokounmpo'] | got [answered] 'In the 2024-25 NBA regular season, Rudy Gobert led the league with the most dunks made, finishing with a total of 267 dunks.'
- 194 (stathead) All Shots Made from 60 ft or further | expected ['Nikola Jokić'] | got [answered] 'During the 2024-25 NBA regular season, there were no made field goals from 60 feet or further. The longest made shot of the season was hit from just inside that'
