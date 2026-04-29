required_packages <- c('readr', 'dplyr', 'plm', 'lmtest', 'sandwich', 'broom', 'jsonlite')
for (pkg in required_packages) {
  if (!requireNamespace(pkg, quietly = TRUE)) {
    stop(paste('Install R package first:', pkg))
  }
}

library(readr)
library(dplyr)
library(plm)
library(lmtest)
library(sandwich)
library(broom)
library(jsonlite)

input_path <- 'data/processed/urfo_panel.csv'
if (!file.exists(input_path)) {
  stop('Файл data/processed/urfo_panel.csv не найден. Создайте его из шаблона и заполните реальными данными.')
}

df <- read_csv(input_path, show_col_types = FALSE)

required <- c('region_code','year','inv_pc','grp_pc','youth_pop_15_29','youth_unemp_rate','educ_index','innov_index')
missing <- setdiff(required, names(df))
if (length(missing) > 0) stop(paste('Нет колонок:', paste(missing, collapse=', ')))

model_df <- df %>%
  arrange(region_code, year) %>%
  group_by(region_code) %>%
  mutate(
    ln_inv_pc = log(inv_pc),
    ln_grp_pc = log(grp_pc),
    ln_youth_pop_15_29 = log(youth_pop_15_29),
    l_ln_youth_pop_15_29 = lag(ln_youth_pop_15_29, 1),
    l_youth_unemp_rate = lag(youth_unemp_rate, 1),
    l_educ_index = lag(educ_index, 1),
    l_innov_index = lag(innov_index, 1),
    l_ln_grp_pc = lag(ln_grp_pc, 1)
  ) %>%
  ungroup() %>%
  filter(
    is.finite(ln_inv_pc),
    is.finite(l_ln_youth_pop_15_29),
    is.finite(l_youth_unemp_rate),
    is.finite(l_educ_index),
    is.finite(l_innov_index),
    is.finite(l_ln_grp_pc)
  )

if (nrow(model_df) < 20) {
  warning('После лагов и удаления пропусков осталось меньше 20 наблюдений. Модель будет очень неустойчивой.')
}

pdata <- pdata.frame(model_df, index = c('region_code', 'year'))

formula_base <- ln_inv_pc ~ l_ln_grp_pc
formula_youth <- ln_inv_pc ~ l_ln_grp_pc + l_ln_youth_pop_15_29 + l_youth_unemp_rate
formula_full <- ln_inv_pc ~ l_ln_grp_pc + l_ln_youth_pop_15_29 + l_youth_unemp_rate + l_educ_index + l_innov_index

m_pool <- plm(formula_full, data = pdata, model = 'pooling')
m_fe_base <- plm(formula_base, data = pdata, model = 'within', effect = 'individual')
m_fe_youth <- plm(formula_youth, data = pdata, model = 'within', effect = 'individual')
m_fe_full <- plm(formula_full, data = pdata, model = 'within', effect = 'individual')

robust_full <- coeftest(m_fe_full, vcov = vcovHC(m_fe_full, type = 'HC1', cluster = 'group'))
coef_df <- tidy(robust_full) %>%
  rename(term = 1, estimate = 2, std_error = 3, statistic = 4, p_value = 5)

reports_dir <- 'reports'
dir.create(reports_dir, showWarnings = FALSE)
write_csv(coef_df, file.path(reports_dir, 'model_coefficients.csv'))

summary_full <- summary(m_fe_full)
model_stats <- list(
  n_obs = nrow(model_df),
  n_regions = length(unique(model_df$region_code)),
  years = sort(unique(model_df$year)),
  r_squared_within = as.numeric(summary_full$r.squared['rsq']),
  adj_r_squared_within = as.numeric(summary_full$r.squared['adjrsq']),
  f_test_fe_vs_pooling = tryCatch({
    test <- pFtest(m_fe_full, m_pool)
    list(statistic = unname(test$statistic), p_value = test$p.value, method = test$method)
  }, error = function(e) list(error = e$message)),
  caveat = 'Малая панель: 6 регионов, 2018–2023. Выводы интерпретировать как ассоциации, не как доказанную причинность.'
)

write_json(model_stats, file.path(reports_dir, 'model_stats.json'), pretty = TRUE, auto_unbox = TRUE)

sink(file.path(reports_dir, 'model_summary.txt'))
cat('Fixed effects model: full specification\n')
print(summary(m_fe_full))
cat('\nRobust HC1 clustered by region\n')
print(robust_full)
cat('\nFE vs pooled OLS test\n')
print(tryCatch(pFtest(m_fe_full, m_pool), error=function(e) e$message))
sink()

print(coef_df)
print(model_stats)
