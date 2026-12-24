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
    return 0;
}
