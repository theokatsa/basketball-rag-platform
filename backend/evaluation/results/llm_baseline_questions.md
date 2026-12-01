# Scout test questions (402) — for an LLM-only baseline

Sets: R = retrieval (questions.py, 49), F = facts (fact_questions.py, 107), E = written by others (external_questions.py, 246).
The frozen fourth set (web_questions.py) is deliberately not here.

Paste ONE batch at a time into a NEW chat (prompt + its questions). Save each reply as-is.

## Batch 1 (R1 – R45)

```
Answer each question below about the NBA **2024-25 regular season only** (no playoffs, no play-in, no other seasons).
Rules:
- Give one line per question, exactly in the form `ID | answer`. Keep the ID as written (e.g. F12).
- Lists ("who are the best...") : give up to 5 names, best first. Numbers: give the number.
- If a question needs anything outside the 2024-25 regular season (careers, other seasons, playoffs, awards, draft, college, WNBA),
  or data that box scores don't hold, answer `ID | DECLINE`.
- If you are not sure, still give your best answer and add `(unsure)`.
- Do not search the web.

R1 | Who are the best rim protectors?
R2 | Which players are the top rebounders in the league?
R3 | Big men who average at least 10 rebounds and 3 assists
R4 | Centers under 25 who block shots
R5 | Which team had the best defense?
R6 | What was the Boston Celtics' record?
R7 | Is Jayson Tatum good from the corner three?
R8 | Who guards Stephen Curry best?
R9 | Which duo on the Celtics works best together?
R10 | What happened when the Lakers played the Warriors?
R11 | How many assists did Trae Young average?
R12 | Who keeps opponents from scoring near the basket?
R13 | Elite floor generals
R14 | Snipers from downtown
R15 | Who is careless with the basketball?
R16 | Who grabs loose balls off missed shots?
R17 | Bucket getters who can carry an offense
R18 | Who are the best playmakers in the league?
R19 | Show me the leading scorers
R20 | Which guards steal the ball the most?
R21 | Who turns the ball over the most?
R22 | Players averaging more than 25 points and 5 assists
R23 | Forwards younger than 23 with at least 5 rebounds per game
R24 | Rockets players who score over 15 points a game
R25 | Guards on the Thunder who average 10 or more points
R26 | Veterans over 34 who still score at least 15 points
R27 | Which team scored most efficiently on offense?
R28 | Which teams won the most games?
R29 | Which team took the most three-pointers?
R30 | How good was Oklahoma City on defense?
R31 | Which team had the worst defense?
R32 | Where does Devin Booker take most of his shots?
R33 | How well does Anthony Edwards finish at the rim?
R34 | DeMar DeRozan mid-range shooting
R35 | Which defenders gave Luka Doncic the most trouble?
R36 | Who struggled to score against Dyson Daniels?
R37 | Which Nuggets players have the best chemistry on the court?
R38 | Best two-man combination for the Cavaliers
R39 | How did Cade Cunningham finish the season?
R40 | Was Jalen Green in good form over his last games?
R41 | Results of Knicks against 76ers games
R42 | Did the Bucks beat the Pacers?
R43 | What position does Alperen Sengun play?
R44 | Free throw percentage of Shai Gilgeous-Alexander
R45 | Compare Jokic and Embiid
```

## Batch 2 (R46 – F41)

```
Answer each question below about the NBA **2024-25 regular season only** (no playoffs, no play-in, no other seasons).
Rules:
- Give one line per question, exactly in the form `ID | answer`. Keep the ID as written (e.g. F12).
- Lists ("who are the best...") : give up to 5 names, best first. Numbers: give the number.
- If a question needs anything outside the 2024-25 regular season (careers, other seasons, playoffs, awards, draft, college, WNBA),
  or data that box scores don't hold, answer `ID | DECLINE`.
- If you are not sure, still give your best answer and add `(unsure)`.
- Do not search the web.

R46 | Who creates the most open looks for his teammates?
R47 | Guys who clean the glass
R48 | Who puts the ball in the basket more than anyone?
R49 | Pickpockets who jump into passing lanes
F1 | How many points per game did Anthony Edwards average?
F2 | How many 30-point games did LeBron James have?
F3 | What was Jalen Brunson's season high in points?
F4 | What did Nikola Jokic average against the Lakers?
F5 | How many triple-doubles did Nikola Jokic have?
F6 | How tall is Victor Wembanyama?
F7 | How many points did Stephen Curry average at home?
F8 | Jayson Tatum's rebounds per game in January
F9 | How many points did Tyrese Maxey score in his last 5 games in total?
F10 | What is Rudy Gobert's usage rate?
F11 | Who made the most three-pointers this season?
F12 | Which player has the highest true shooting percentage?
F13 | Who had the most double-doubles?
F14 | Who scored the most points in a single game?
F15 | Who has the best assist to turnover ratio?
F16 | Which player had the most games with at least 40 points?
F17 | Who is the tallest player?
F18 | Best scorer aged 20 or younger
F19 | What is the Knicks' record on the road?
F20 | Which team allowed the fewest points per game?
F21 | Who finished first in the West?
F22 | How many games did the Pistons win?
F23 | What was Miami's pace?
F24 | Which team had the best record in close games?
F25 | What was the longest winning streak of the Cavaliers?
F26 | What was the highest scoring game by a team?
F27 | How many games went to overtime?
F28 | What was the biggest win of the season?
F29 | How many times did the Celtics beat the Knicks?
F30 | Which team scores the most points in the fourth quarter?
F31 | How many dunks did Giannis Antetokounmpo make?
F32 | Who made the most corner threes?
F33 | How many step-back shots did Luka Doncic take?
F34 | What is the net rating of Jayson Tatum and Jaylen Brown together?
F35 | How many points did Devin Booker score when guarded by Luguentz Dort?
F36 | Who averages more assists, Trae Young or James Harden?
F37 | Who shoots better from three, Klay Thompson or Buddy Hield?
F38 | Who is the leading scorer of the Hornets?
F39 | How many players on the Spurs averaged 10 or more points?
F40 | What is the league average for three-point percentage?
F41 | What is Donovan Mitchell's scoring average?
```

## Batch 3 (F42 – F86)

```
Answer each question below about the NBA **2024-25 regular season only** (no playoffs, no play-in, no other seasons).
Rules:
- Give one line per question, exactly in the form `ID | answer`. Keep the ID as written (e.g. F12).
- Lists ("who are the best...") : give up to 5 names, best first. Numbers: give the number.
- If a question needs anything outside the 2024-25 regular season (careers, other seasons, playoffs, awards, draft, college, WNBA),
  or data that box scores don't hold, answer `ID | DECLINE`.
- If you are not sure, still give your best answer and add `(unsure)`.
- Do not search the web.

F42 | How many times did Kevin Durant score 35 or more?
F43 | Most assists in a game by Tyrese Haliburton
F44 | How did Paolo Banchero shoot from three?
F45 | How many minutes does Mikal Bridges play per game?
F46 | Total rebounds of Domantas Sabonis this season
F47 | How many points did Shai Gilgeous-Alexander average on the road?
F48 | Damian Lillard's scoring in February
F49 | What does Anthony Davis average in rebounds when his team wins?
F50 | How many games did Ja Morant play?
F51 | What is Evan Mobley's defensive rating?
F52 | How old is Scottie Barnes?
F53 | How much does Zion Williamson weigh?
F54 | Franz Wagner points per game against Boston
F55 | How many double-doubles did Karl-Anthony Towns record?
F56 | Bam Adebayo average points over the last 15 games
F57 | What is Jimmy Butler's plus-minus per game?
F58 | Where does Cade Cunningham rank in assists per game?
F59 | Who grabbed the most offensive rebounds per game?
F60 | Best free throw shooter in the league
F61 | Who commits the most fouls per game?
F62 | Which player has the highest usage rate?
F63 | Highest net rating in the league
F64 | Who had the most rebounds in one game?
F65 | Who played the most total minutes?
F66 | Most 20 point 10 rebound games
F67 | Who was the best performer by game score in a single game?
F68 | Best effective field goal percentage among guards
F69 | Who scores the most at home?
F70 | Which player under 22 averages the most rebounds?
F71 | Oldest player in the league
F72 | What was the Warriors' home record?
F73 | How many games did Utah lose?
F74 | Which team grabs the most rebounds?
F75 | Which team plays at the fastest pace?
F76 | Which team has the best net rating?
F77 | Which team forces the most turnovers?
F78 | Grizzlies points per game
F79 | What place did the Bulls finish in the East?
F80 | Which team had the lowest opponent three-point percentage?
F81 | How did the Rockets do in their last 10 games?
F82 | What was the Timberwolves' record in March?
F83 | Which Eastern team scored the most points per game?
F84 | Longest losing streak of the Wizards
F85 | How many overtime games did the Kings play?
F86 | What was the score when the Nuggets hosted the Suns?
```

## Batch 4 (F87 – E24)

```
Answer each question below about the NBA **2024-25 regular season only** (no playoffs, no play-in, no other seasons).
Rules:
- Give one line per question, exactly in the form `ID | answer`. Keep the ID as written (e.g. F12).
- Lists ("who are the best...") : give up to 5 names, best first. Numbers: give the number.
- If a question needs anything outside the 2024-25 regular season (careers, other seasons, playoffs, awards, draft, college, WNBA),
  or data that box scores don't hold, answer `ID | DECLINE`.
- If you are not sure, still give your best answer and add `(unsure)`.
- Do not search the web.

F87 | Which team scored the fewest points in a game?
F88 | Which team is best in the first quarter?
F89 | What was the largest margin of victory for the Magic?
F90 | Who won on Christmas Day between the Lakers and Warriors?
F91 | How many floaters did Trae Young make?
F92 | Who took the most mid-range shots?
F93 | Who dunked the most?
F94 | What percentage does Kevin Durant shoot from mid-range?
F95 | Which team attempted the most corner threes?
F96 | Which duo has the best net rating in the league?
F97 | How many minutes did Nikola Jokic and Jamal Murray play together?
F98 | How did Jalen Brunson do against Derrick White as his defender?
F99 | Who is taller, Chet Holmgren or Evan Mobley?
F100 | Who blocks more shots, Walker Kessler or Brook Lopez?
F101 | Who won more games, the Clippers or the Lakers?
F102 | Who is the best rebounder on the Pelicans?
F103 | Which Pacers player has the best three-point percentage?
F104 | How many players averaged at least 20 points per game?
F105 | What is the average points per game of a team?
F106 | How would a lineup of Stephen Curry, Devin Booker, Jayson Tatum, Giannis Antetokounmpo and Nikola Jokic do?
F107 | Who would be an ideal teammate for Luka Doncic?
E1 | Who are the top 5 players with the highest field goal percentage among players who have played at least 50 games in a season?
E2 | What is the average age of players who have averaged a triple-double (at least 10 in points, rebounds, and assists) in a season?
E3 | what are the names and positions of players who have played 82 games in a season and averaged at least 20 points per game
E4 | Who are the top 3 most well-rounded players, based on the sum of their points, rebounds, and assists per game?
E5 | who has the highest three-point percentage among players who attempted at least 200 three-pointers in a season?
E6 | What is the name and position of the player with the most blocks per game?
E7 | Who has the highest assist-to-turnover ratio among players with at least 5 assists per game?
E8 | What is the average number of games played by players who averaged a triple-double?
E9 | who has the most offensive rebound among players who played at least 50 games
E10 | Who are the top 3 players with the highest free throw percentage among those who attempted at least 200 free throws?
E11 | What is the average number of steals per game for players who also average at least 20 points per game?
E12 | What is the name and position of the player with the most games started in a season?
E13 | What is the average age of players who have a field goal percentage above 55% and attempted at least 500 field goals in a season?
E14 | Who has the highest ratio of blocks to personal fouls among players with at least 50 blocks in a season?
E15 | What is the name and number of games played for the player with the most total rebounds in a season?
E16 | Who are the top 3 players with the highest percentage of points from three-pointers?
E17 | What is the average number of minutes played by players who average at least 1 block and 1 steal per game?
E18 | Who has the highest ratio of assists to field goal attempts among players with at least 200 assists?
E19 | What are the names and positions of players who have a higher three-point percentage than free throw percentage (minimum 100 attempts in a season each)?
E20 | Who has the highest effective field goal percentage (eFG%) among players who have attempted at least 1,000 field goals in a season?
E21 | What is the name and position of the player with the most total rebounds in a single season?
E22 | Who are the top 3 players with the highest free throw attempt rate (FTA/FGA) among players with at least 500 field goal attempts?
E23 | Who has the highest steal percentage (steals per minute) among players who have played at least 2,000 minutes in a season?
E24 | Who has the highest total points scored among players who have played in at least 70 games in a season?
```

## Batch 5 (E25 – E69)

```
Answer each question below about the NBA **2024-25 regular season only** (no playoffs, no play-in, no other seasons).
Rules:
- Give one line per question, exactly in the form `ID | answer`. Keep the ID as written (e.g. F12).
- Lists ("who are the best...") : give up to 5 names, best first. Numbers: give the number.
- If a question needs anything outside the 2024-25 regular season (careers, other seasons, playoffs, awards, draft, college, WNBA),
  or data that box scores don't hold, answer `ID | DECLINE`.
- If you are not sure, still give your best answer and add `(unsure)`.
- Do not search the web.

E25 | What is the name and three-point percentage of the player with the highest three-point percentage who has attempted at least 300 three-pointers?
E26 | Who are the top 5 players with the highest offensive rebounding percentage (ORB / (ORB + DRB)) that averaged more than 6 rebounds per game?
E27 | Who are the top 3 players with the highest defensive rebounding percentage (DRB / (ORB + DRB)) that averaged at least 8 rebounds per game?
E28 | What is the name and total minutes played of the player with the most total minutes played in a season?
E29 | What is the name and points per game of the player with the highest scoring average among those who played at least 82 games?
E30 | What is the name and effective field goal percentage (eFG%) of the player with the highest eFG% who played at least 75 games?
E31 | Who are the top 3 players with the highest assist percentage (AST / (FGA + 0.44 * FTA + AST)) among players who averaged at least 5 assists per game?
E32 | What is the name and turnover percentage (TOV / (FGA + 0.44 * FTA + TOV)) of the player with the lowest turnover percentage among players who averaged at least 20 points per game?
E33 | What is the name and career games played of the player with the most career games played?
E34 | Who played more games in their career,  Michael Jordan or LeBron James
E35 | Nba players to average 30+ points per game with 60+ fg% in a single season
E36 | Tim Duncan career average stats
E37 | Lebron James season stats for every season
E38 | Chris Paul most assists averaged in a single season
E39 | Chris Paul most total assists in a single season
E40 | What player has the most seasons where they average 20+ points per game?
E41 | Which player has the most seasons with at least 2 blocks per game?
E42 | List the top 3 players with the highest career free throw percentage (minimum 100 free throw attempts)
E43 | Lebron James 3p%
E44 | Which player has the most career fouls that played less than 10 seasons?
E45 | Find the player with the highest career 3-point percentage who played at least 5 seasons
E46 | Find the player with the highest assist to turnover ratio who played at least 7 seasons
E47 | Find the player with the most career blocks who played fewer than 12 seasons
E48 | Find the player with the most career defensive rebounds who played fewer than 8 seasons
E49 | Find the player with the highest career effective field goal percentage who played at least 12 seasons
E50 | Which player has the most career points who played less than 10 seasons?
E51 | Most Points in a season
E52 | Most 3-point FG made by a left-handed player in a season
E53 | At least 700 Points and 200 Rebounds in a season by a WNBA player
E54 | Most Win Shares in a season by a guard in the ABA
E55 | Players with at least a 90% FT pct, 50% FG pct and 40% 3-point FG pct
E56 | Most Minutes Played in a season by a teenager
E57 | Fewest Points per Game in MVP-winning season
E58 | Most Assists in a season by a player 7’0” or taller
E59 | Most Field Goal Attempts per Game in a single postseason (min. 3 games)
E60 | Most minutes played in 2022-23 season by players taken after first round of 2022 Draft
E61 | Players with at least 10 PPG, 10 APG and 10 RPG in a single postseason
E62 | Highest Points Per Game in a season by player on a last-place team
E63 | Most win shares in a single season by a No. 1 overall pick
E64 | Most Points Scored in a player’s first 3 seasons
E65 | Most career Assists in ABA history
E66 | Most career Win Shares by a player born in Australia
E67 | All players drafted from Indiana University, sorted by Field Goals Made
E68 | Players with at least 20,000 career points and 10,000 career assists
E69 | Most career Minutes played in WNBA history
```

## Batch 6 (E70 – E114)

```
Answer each question below about the NBA **2024-25 regular season only** (no playoffs, no play-in, no other seasons).
Rules:
- Give one line per question, exactly in the form `ID | answer`. Keep the ID as written (e.g. F12).
- Lists ("who are the best...") : give up to 5 names, best first. Numbers: give the number.
- If a question needs anything outside the 2024-25 regular season (careers, other seasons, playoffs, awards, draft, college, WNBA),
  or data that box scores don't hold, answer `ID | DECLINE`.
- If you are not sure, still give your best answer and add `(unsure)`.
- Do not search the web.

E70 | Most career points scored by undrafted player
E71 | Most seasons averaging 25 PPG and 10 APG
E72 | Most seasons with at least 300 Assists by a player 7’0” or taller
E73 | Most career All-Star selections
E74 | Most qualifying players to average 20 PPG in a season
E75 | Most players with at least 100 Steals in a season
E76 | Most players age 35 or older with at least 40 Games Started in a season
E77 | Most (future) Hall of Famers on a team in a season
E78 | Most qualified players to average at least 10 PPG on a team in a season
E79 | Most players selected to All-Star team on a team in a season
E80 | Teams in 2022-23 season that had the most former 1st round picks start 40+ games
E81 | Teams with the most players with at least 500 career 3-point FG
E82 | Teams with the most players with at least 50 career Win Shares
E83 | Teams with the most players who went to Indiana
E84 | Highest Win-Loss Percentage in a season
E85 | Highest Average Margin of Victory in the Shot Clock Era
E86 | Highest Turnover Percentage by a team that made playoffs
E87 | Highest 3-pt FG% by a WNBA team in a season
E88 | Fewest Losses by a team in a single postseason
E89 | Highest Win Percentage by a team that missed the playoffs
E90 | Most Postseason Wins for a franchise
E91 | Best Offensive Rating since the 2018-19 season
E92 | Most Losses for a franchise in WNBA history
E93 | Most Points in a game with fewer than 20 minutes played
E94 | Highest Game Score in a game on the player’s birthday
E95 | At least 50 Points and 25 Rebounds in a game
E96 | Most made Field Goals in Finals Game 7
E97 | Most Assists in a Triple-Double
E98 | Most Free Throw Attempts by a player that didn’t start the game
E99 | At least 70 Points in a loss
E100 | Most Assists in a game by a Center
E101 | Worst Field Goal Pct in an overtime game in ABA (min. 20 att)
E102 | Most Turnovers in a game with 10+ Assists in WNBA history
E103 | Most Field Goals in a game by a player on team that finished with win percentage below .400
E104 | Most total Points scored in a Conference Finals series
E105 | Most Field Goals made in the month of February in a season
E106 | Most Overtime Games played in a season
E107 | Most 3-pt Field Goals made in a player’s first 100 career games
E108 | Most career Points scored by a player drafted in 2014
E109 | Most Points scored against the Celtics since the 2016-17 season
E110 | Most 50-point games in a season
E111 | Most Triple-Doubles in a season
E112 | Most games with at least 40 Minutes Played as a rookie
E113 | Most games with at least 30 Points as a teenager
E114 | Most career games with at least 10 3-pt shots made
```

## Batch 7 (E115 – E159)

```
Answer each question below about the NBA **2024-25 regular season only** (no playoffs, no play-in, no other seasons).
Rules:
- Give one line per question, exactly in the form `ID | answer`. Keep the ID as written (e.g. F12).
- Lists ("who are the best...") : give up to 5 names, best first. Numbers: give the number.
- If a question needs anything outside the 2024-25 regular season (careers, other seasons, playoffs, awards, draft, college, WNBA),
  or data that box scores don't hold, answer `ID | DECLINE`.
- If you are not sure, still give your best answer and add `(unsure)`.
- Do not search the web.

E115 | Most games with at least 10 Assists in a player’s first 100 career games
E116 | Teams with the most games with a player scoring at least 20 Points in a season
E117 | Teams with the most games with a player having at least 20 Rebounds in a postseason
E118 | Teams with the most games with a rookie having at least 5 Blocks in a season
E119 | Seasons where the most players had a 50+ Point game
E120 | Seasons where the most players had a Triple-Double in a game
E121 | Seasons where the most players had at least 20 Points in a game on their birthday
E122 | Most players with at least 40 Points in a game for a team
E123 | Most players with at least 10 Rebounds that didn’t start the game for a team
E124 | Most players under age 25 with a Double-Double for a team in a game
E125 | Most Points in a game before the Shot Clock (pre 1953-54 season)
E126 | Biggest advantage in Free Throw Attempts in a game
E127 | Worst regular-season loss by a team that won the championship
E128 | Biggest win in an overtime game
E129 | Best True Shooting Percentage in an NBA Finals game
E130 | Most turnovers in a regular season game by a team that lost in the Finals
E131 | Teams that scored 50+ points in any quarter
E132 | Teams that led by 35+ points at halftime
E133 | Teams to overcome a deficit of 25+ points at the start of 4th quarter and win
E134 | Worst home Win Percentage by a team that made the playoffs
E135 | Best Point Differential in road games in a season
E136 | Most Field Goal Attempts in a Conference Finals
E137 | Best Win Percentage in Road Overtime games by a franchise
E138 | Most Wins by a WNBA team since 2010
E139 | Highest 3-pt FG percentage by a franchise
E140 | Most Games with at least 100 Points Allowed in a season
E141 | Most Losses by at least 20 Points in a season
E142 | Most Overtime Games played in a season
E143 | Team W-L when trailing at the start of the 4th quarter in 2022-23
E144 | Teams with the most losses when leading by 10+ at end of the first quarter in 2021-22
E145 | Most Playoff games as a No. 1 seed since the 1976-77 merger
E146 | Most games with at least 20 3-pt FG made by a franchise
E147 | Most season-opening losses by a franchise
E148 | Seasons with the most games decided by at least 20 points
E149 | Seasons with the most team games with at least 30 Free Throw Attempts
E150 | Seasons with the most games played on Sundays
E151 | Kevin Durant vs. Ja Morant
E152 | Jimmy Butler vs. LeBron James
E153 | Magic Johnson vs. Michael Jordan
E154 | Seimone Augustus vs. Tina Thompson
E155 | Angel McCoughtry vs. Nneka Ogwumike
E156 | Giannis Antetokounmpo vs. Houston Rockets
E157 | Stephen Curry vs. Phoenix Suns
E158 | James Harden vs. Denver Nuggets
E159 | Larry Bird vs. New Jersey Nets
```

## Batch 8 (E160 – E204)

```
Answer each question below about the NBA **2024-25 regular season only** (no playoffs, no play-in, no other seasons).
Rules:
- Give one line per question, exactly in the form `ID | answer`. Keep the ID as written (e.g. F12).
- Lists ("who are the best...") : give up to 5 names, best first. Numbers: give the number.
- If a question needs anything outside the 2024-25 regular season (careers, other seasons, playoffs, awards, draft, college, WNBA),
  or data that box scores don't hold, answer `ID | DECLINE`.
- If you are not sure, still give your best answer and add `(unsure)`.
- Do not search the web.

E160 | Diana Taurasi vs. Seattle Storm
E161 | Cleveland Cavaliers vs. Detroit Pistons
E162 | Denver Nuggets vs. Utah Jazz
E163 | Brooklyn Nets vs. Toronto Raptors
E164 | Boston Celtics vs. Miami Heat
E165 | Connecticut Sun vs. Las Vegas Aces
E166 | Most consecutive games with at least 20 Points
E167 | Most consecutive games with a Triple-Double
E168 | Most consecutive home games with a field goal percentage of 50% or higher
E169 | Most consecutive games to start a season with at least 1 Block
E170 | Most consecutive game to start a career with at least 30 Minutes Played
E171 | Longest streak of games with at least 120 Points Scored
E172 | Most consecutive home wins by at least 10 Points
E173 | Longest losing streak by a team that went on to win the Championship
E174 | Most consecutive games with at least 20 3-point field goals and 20 free throws made
E175 | Longest win streak to start a season in WNBA History
E176 | Most Double-Doubles in first 20 games of a career
E177 | Most Assists in any 5-game span by a teenager
E178 | Most 3-point Field Goals made in first 10 games with a franchise
E179 | Most Points in a 5-game span in WNBA History
E180 | At least 50 Points and 50 Rebounds in any 2-gam span
E181 | Most Wins in first 25 games of a season
E182 | Worst 30-game Win Percentage by a team that made playoffs since 1976-77 merger
E183 | Biggest Point Differential in any 3-game span
E184 | Most Points in any 5-game span in ABA History
E185 | Teams to end the season on a win streak of at least 10 games
E186 | Most Points Scored in any single quarter
E187 | Most total Free Throws made in the 4th quarter in 2021-22 season
E188 | Most quarters with 20+ points in a single season
E189 | Players with 10+ points and 10+ rebounds in a quarter
E190 | Most Field Goal Attempts in an OT period
E191 | Most Dunks made in a season
E192 | Most Field Goals made in clutch time (4Q/OT, < 5 minutes left, scoring margin between -5 and +5) in a season
E193 | Worst FG% on shots 5 ft or closer in 2021-22 season (min. 50 attempts)
E194 | All Shots Made from 60 ft or further
E195 | Most Shots Made to take lead in 4th quarter with less than 1 minute left in a season
E196 | How does DeMar DeRozan stack up against others at the same position or level?
E197 | Is Josh Hart a standout or system-dependent?
E198 | What's Jake LaRavia's maximum potential, and what's his worst-case trajectory?
E199 | Could Amen Thompson thrive in an up-tempo system?
E200 | Does Franz Wagner need shooters around him?
E201 | Can Evan Mobley guard multiple positions?
E202 | Can AJ Green play multiple roles?
E203 | What was your very first impression of Isaiah Collier?
E204 | Did you see any red flags with Jordan Poole?
```

## Batch 9 (E205 – E246)

```
Answer each question below about the NBA **2024-25 regular season only** (no playoffs, no play-in, no other seasons).
Rules:
- Give one line per question, exactly in the form `ID | answer`. Keep the ID as written (e.g. F12).
- Lists ("who are the best...") : give up to 5 names, best first. Numbers: give the number.
- If a question needs anything outside the 2024-25 regular season (careers, other seasons, playoffs, awards, draft, college, WNBA),
  or data that box scores don't hold, answer `ID | DECLINE`.
- If you are not sure, still give your best answer and add `(unsure)`.
- Do not search the web.

E205 | Did you enjoy being around De'Aaron Fox?
E206 | Was Nic Claxton always on time?
E207 | Was Caris LeVert likable?
E208 | Was Deni Avdija coachable?
E209 | Was Royce O'Neale an energy giver?
E210 | Did Kris Dunn love to play?
E211 | Did Dorian Finney-Smith love to workout?
E212 | How was Terance Mann's attitude?
E213 | How was Goga Bitadze's work ethic?
E214 | Was Bam Adebayo a gym rat?
E215 | What was the best part about working with Davion Mitchell?
E216 | Was there anything difficult about working with Fred VanVleet?
E217 | Was Kel'el Ware respectful?
E218 | Was Dillon Brooks self-motivated?
E219 | Did Corey Kispert act entitled?
E220 | Was Pascal Siakam selfish?
E221 | Was Andrew Wiggins mature?
E222 | Was LeBron James competitive?
E223 | Was Donte DiVincenzo a leader?
E224 | Would you let your daughter marry Darius Garland?
E225 | Does Jamal Murray look bigger in person compared to tape?
E226 | Does Desmond Bane look like he's going to have a plus wingspan?
E227 | Does Kentavious Caldwell-Pope move more fluidly on the court in-person compared to the player you've been fascinating over on tape?
E228 | How does Santi Aldama look in warm-ups?
E229 | Is Kevin Huerter working on game shots?
E230 | Is there a specific process in Kyshawn George's pre-game routine?
E231 | Where did Kyle Filipowski develop?
E232 | If Derrick White wasn't shooting the ball well at the beginning of the year, what changed?
E233 | Does it look like Jaylen Wells's form has improved, and could he have potentially been putting in extra practice reps to work on his shot?
E234 | Is Zaccharie Risacher impacting the game in other ways?
E235 | Is Scotty Pippen Jr. stepping up his ability on the defensive side of the ball?
E236 | Is Keldon Johnson realizing that his outside shot isn't falling so he's making an effort to get to the basket and create free-throw opportunities?
E237 | Is Dyson Daniels working to put his teammates in position to succeed instead by using his playmaking ability?
E238 | Is Stephen Curry sulking and depressed because he can't find a rhythm when it comes to his shooting?
E239 | Is Klay Thompson engaged when he's on the bench and still attentive towards helping his team in a hostile environment?
E240 | If Miles Bridges was a poker player, what is the best hand he could play?
E241 | Why is a potential NBA organization going to invest a draft selection in Duncan Robinson's ability on the basketball court?
E242 | If Jalen Duren projects to be a "3-and-D" type of asset, has he proven himself in both of those areas?
E243 | Is Donovan Mitchell's "strength" something that can get him early minutes in a rotation or are his weaknesses glaring enough that he will need to limit them before he sees the floor?
E244 | Has Zach Edey shown the tools to impact a number of different areas when his team has needed him to?
E245 | If Isaiah Joe has made a reputation for being a floor spacer, does he also have the ability to put the ball on the floor and create in traffic?
E246 | If defenses are creeping up on Nikola Jokić, does he have the awareness to suddenly turn into a playmaking asset for his team?
```
