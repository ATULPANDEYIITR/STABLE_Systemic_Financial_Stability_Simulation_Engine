#include "stable/engine.hpp"

#include <iomanip>
#include <iostream>
#include <vector>

int main() {
    using stable::Bank;
    using stable::Scenario;
    const std::vector<Bank> banks{
        {"bank-a", "Northstar Bank", 120.0, 13.0, 18.0, 1.15},
        {"bank-b", "Meridian Bank", 100.0, 11.0, 14.0, 1.00},
        {"bank-c", "Pioneer Bank", 85.0, 9.0, 12.0, 1.25},
        {"bank-d", "Summit Bank", 75.0, 8.0, 11.0, 0.90},
        {"bank-e", "Harbor Bank", 65.0, 7.0, 10.0, 1.05},
    };
    const std::vector<std::vector<double>> exposures{
        {0.0, 12.0, 5.0, 0.0, 2.0},
        {8.0, 0.0, 10.0, 4.0, 0.0},
        {3.0, 9.0, 0.0, 8.0, 2.0},
        {0.0, 5.0, 6.0, 0.0, 7.0},
        {2.0, 0.0, 4.0, 6.0, 0.0},
    };
    const Scenario adverse{"Adverse", 0.075, 0.09, 0.35, 0.22};

    try {
        const auto result = stable::run_stress_test(banks, exposures, adverse);
        std::cout << "STABLE C++17 deterministic reference engine\n"
                  << "Institutions: " << result.institution_count << "\n"
                  << "Defaults: " << result.defaulted_institutions << "\n"
                  << std::fixed << std::setprecision(4)
                  << "System loss / assets: " << result.system_loss_to_assets * 100.0 << "%\n"
                  << "Defaulted asset share: " << result.defaulted_asset_share * 100.0 << "%\n"
                  << "Contagion rounds: " << result.contagion_rounds << "\n"
                  << "Liquidity facility support: " << result.liquidity_facility_support << "\n"
                  << "Netting benefit: " << result.netting_benefit << "\n";
        return 0;
    } catch (const std::exception& error) {
        std::cerr << "STABLE simulation error: " << error.what() << '\n';
        return 2;
    }
}
