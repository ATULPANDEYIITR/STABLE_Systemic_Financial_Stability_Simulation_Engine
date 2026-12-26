#include "stable/engine.hpp"

#include <cmath>
#include <stdexcept>
#include <vector>

namespace {
void require(bool condition, const char* message) {
    if (!condition) throw std::runtime_error(message);
}
}

int main() {
    const std::vector<stable::Bank> banks{
        {"creditor", "Creditor", 100.0, 10.0, 20.0, 0.0},
        {"borrower", "Borrower", 20.0, 5.0, 10.0, 1.0},
    };
    const std::vector<std::vector<double>> exposures{{0.0, 20.0}, {0.0, 0.0}};
    const stable::Scenario scenario{"Contagion test", 0.30, 0.0, 0.0, 0.0};
    const auto result = stable::run_stress_test(banks, exposures, scenario);
    require(result.institution_count == 2, "institution count mismatch");
    require(result.defaulted_institutions == 2, "default count mismatch");
    require(result.institutions[1].failure_round == 0, "borrower failure round mismatch");
    require(result.institutions[0].failure_round == 1, "creditor failure round mismatch");
    require(std::abs(result.institutions[0].contagion_loss - 20.0) < 1e-9, "contagion loss mismatch");

    bool rejected = false;
    try {
        const stable::Scenario invalid{"Invalid", 1.5, 0.0, 0.4, 0.2};
        (void)stable::run_stress_test(banks, exposures, invalid);
    } catch (const std::invalid_argument&) {
        rejected = true;
    }
    require(rejected, "invalid scenario was not rejected");

    const std::vector<stable::Bank> policy_banks{
        {"creditor", "Creditor", 100.0, 25.0, 20.0, 0.0},
        {"borrower", "Borrower", 20.0, 5.0, 10.0, 1.0},
    };
    const std::vector<std::vector<double>> reciprocal_exposures{{0.0, 20.0}, {5.0, 0.0}};
    const stable::Scenario policy_scenario{"Policy", 0.30, 0.0, 0.0, 0.0, 0.0, 1.0};
    const auto policy_result = stable::run_stress_test(policy_banks, reciprocal_exposures, policy_scenario);
    require(std::abs(policy_result.institutions[0].contagion_loss - 15.0) < 1e-9, "netting loss mismatch");
    require(std::abs(policy_result.netting_benefit - 5.0) < 1e-9, "netting benefit mismatch");

    const std::vector<stable::Bank> liquidity_banks{
        {"a", "A", 100.0, 20.0, 0.0, 0.0},
        {"b", "B", 100.0, 20.0, 0.0, 0.0},
    };
    const std::vector<std::vector<double>> no_exposures{{0.0, 0.0}, {0.0, 0.0}};
    const stable::Scenario backstop{"Backstop", 0.0, 0.20, 0.4, 0.50, 0.50, 0.0};
    const auto backstop_result = stable::run_stress_test(liquidity_banks, no_exposures, backstop);
    require(std::abs(backstop_result.institutions[0].fire_sale_loss - 5.0) < 1e-9, "backstop fire-sale mismatch");
    require(std::abs(backstop_result.institutions[0].liquidity_facility_support - 10.0) < 1e-9, "backstop support mismatch");

    const std::vector<stable::Bank> cascade_banks{
        {"a", "Initially failed lender", 100.0, 10.0, 10.0, 1.0},
        {"b", "Intermediate lender", 100.0, 10.0, 10.0, 0.0},
        {"c", "Initial borrower default", 100.0, 5.0, 10.0, 0.5},
    };
    const std::vector<std::vector<double>> cascade_exposures{
        {0.0, 30.0, 0.0},
        {0.0, 0.0, 20.0},
        {0.0, 0.0, 0.0},
    };
    const stable::Scenario cascade_scenario{"Multi-round loss recognition", 0.10, 0.0, 0.0, 0.0};
    const auto cascade_result = stable::run_stress_test(cascade_banks, cascade_exposures, cascade_scenario);
    require(cascade_result.institutions[0].defaulted, "initial lender should remain defaulted");
    require(cascade_result.institutions[0].failure_round == 0, "initial lender round mismatch");
    require(std::abs(cascade_result.institutions[0].contagion_loss - 30.0) < 1e-9,
            "already-defaulted lender should recognize later counterparty loss");
    require(cascade_result.institutions[1].failure_round == 1, "intermediate lender round mismatch");
    require(cascade_result.contagion_rounds == 2, "contagion round count mismatch");
    require(std::abs(cascade_result.total_system_losses - 65.0) < 1e-9,
            "multi-round system loss mismatch");
    const std::vector<stable::Bank> oversized_banks{
        {"large-a", "Large Bank A", 1e307, 1.0, 0.0, 1.0},
        {"large-b", "Large Bank B", 1e307, 1.0, 0.0, 1.0},
    };
    const std::vector<std::vector<double>> oversized_exposures{
        {0.0, 0.0}, {0.0, 0.0},
    };
    bool scale_rejected = false;
    try {
        (void)stable::run_stress_test(
            oversized_banks, oversized_exposures, cascade_scenario
        );
    } catch (const std::invalid_argument&) {
        scale_rejected = true;
    }
    require(scale_rejected, "unsafe aggregate balance-sheet scale was not rejected");
    return 0;
}
