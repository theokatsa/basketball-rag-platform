-- Season totals for one part of the game: a quarter, a half, overtime, clutch time.
-- From NBA.com's own splits (stats.nba.com, the Period / GameSegment filters and the clutch dashboards), so free
-- throws, rebounds, minutes and plus-minus are counted exactly as NBA.com counts them in that part.
--   part: q1 q2 q3 q4 | first_half second_half | overtime | clutch | last_2_minutes
--   clutch          the last 5 minutes of the fourth quarter or overtime, the score within 5 points (NBA.com's definition)
--   last_2_minutes  the last 2 minutes of the fourth quarter or overtime, the score within 5 points
--   gp              games in which the player (team) played in that part; won and lost are those games' results
-- Filled by: python scripts/ingest_season.py --season <season> parts   (and --postseason for the playoffs)
-- Teams' quarters, halves and overtime come from team_period_scores, game by game; team_part_stats holds clutch time.

create table if not exists player_part_stats (
    player_id bigint not null references players(id),
    season text not null,
    part text not null,
    nba_team_id integer,
    gp integer not null, won integer not null, lost integer not null, minutes real not null,
    points integer not null, fgm integer not null, fga integer not null, tpm integer not null, tpa integer not null,
    ftm integer not null, fta integer not null, oreb integer not null, dreb integer not null, reb integer not null,
    ast integer not null, stl integer not null, blk integer not null, tov integer not null, pf integer not null,
    plus_minus integer not null,
    primary key (player_id, season, part)
);

create table if not exists team_part_stats (
    nba_team_id integer not null,
    season text not null,
    part text not null,
    gp integer not null, won integer not null, lost integer not null, minutes real not null,
    points integer not null, fgm integer not null, fga integer not null, tpm integer not null, tpa integer not null,
    ftm integer not null, fta integer not null, oreb integer not null, dreb integer not null, reb integer not null,
    ast integer not null, stl integer not null, blk integer not null, tov integer not null, pf integer not null,
    plus_minus integer not null,
    primary key (nba_team_id, season, part)
);

create table if not exists postseason_player_part_stats (like player_part_stats including defaults);
create table if not exists postseason_team_part_stats (like team_part_stats including defaults);
alter table postseason_player_part_stats add column if not exists season_type text not null default 'Playoffs';
alter table postseason_team_part_stats add column if not exists season_type text not null default 'Playoffs';
create unique index if not exists postseason_player_part_stats_key on postseason_player_part_stats (player_id, season, season_type, part);
create unique index if not exists postseason_team_part_stats_key on postseason_team_part_stats (nba_team_id, season, season_type, part);

alter table player_part_stats enable row level security;
alter table team_part_stats enable row level security;
alter table postseason_player_part_stats enable row level security;
alter table postseason_team_part_stats enable row level security;
