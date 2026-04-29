library(readr)
library(dplyr)
library(plm)
library(lmtest)
library(sandwich)

panel <- read_delim("urfo_panel.csv", delim = ";", locale = locale(encoding = "UTF-8"), show_col_types = FALSE)

required <- c("region_code", "year", "inv_pc", "grp_pc", "innov_index")
missing_required <- setdiff(required, names(panel))
if (length(missing_required) > 0) stop(paste("Missing columns:", paste(missing_required, collapse = ", ")))

panel <- panel %>%
  arrange(region_code, year) %>%
  group_by(region_code) %>%
  mutate(
    ln_inv_pc = log(inv_pc),
    ln_grp_pc = log(grp_pc),
    ln_youth_pop_15_29 = ifelse(!is.na(youth_pop_15_29), log(youth_pop_15_29), NA_real_),
    l_ln_youth_pop_15_29 = lag(ln_youth_pop_15_29, 1),
    l_youth_unemp_rate = lag(youth_unemp_rate, 1),
    l_youth_emp_rate = lag(youth_emp_rate, 1),
    l_educ_index = lag(educ_index, 1),
    l_innov_index = lag(innov_index, 1),
    l_ln_grp_pc = lag(ln_grp_pc, 1),
    l_wage = lag(wage, 1),
    l_migration_rate = lag(migration_rate, 1)
  ) %>%
  ungroup()

model_data <- panel %>%
  select(region_code, year, ln_inv_pc, l_ln_youth_pop_15_29, l_youth_unemp_rate, l_educ_index, l_innov_index, l_ln_grp_pc) %>%
  tidyr::drop_na()

print(table(model_data$region_code))
print(paste("N after lags and NA removal:", nrow(model_data)))

pdata <- pdata.frame(model_data, index = c("region_code", "year"))

model_fe <- plm(
  ln_inv_pc ~ l_ln_youth_pop_15_29 + l_youth_unemp_rate + l_educ_index + l_innov_index + l_ln_grp_pc,
  data = pdata,
  model = "within",
  effect = "individual"
)

print(summary(model_fe))
print(coeftest(model_fe, vcov = vcovHC(model_fe, type = "HC1", cluster = "group")))

model_pool <- plm(
  ln_inv_pc ~ l_ln_youth_pop_15_29 + l_youth_unemp_rate + l_educ_index + l_innov_index + l_ln_grp_pc,
  data = pdata,
  model = "pooling"
)
print(pFtest(model_fe, model_pool))

write.csv(as.data.frame(coeftest(model_fe, vcov = vcovHC(model_fe, type = "HC1", cluster = "group"))), "model_fe_robust_results.csv", row.names = TRUE)
