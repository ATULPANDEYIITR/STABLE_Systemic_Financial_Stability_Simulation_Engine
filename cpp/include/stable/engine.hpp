#pragma once

#include <optional>
#include <string>
#include <vector>

namespace stable {

struct Bank {
    std::string id;
    std::string name;
    double total_assets{};
    double equity{};
    double liquid_assets{};
    double market_sensitivity{1.0};
};

struct Scenario {
    std::string name;
    double asset_loss_rate{};
    double funding_outflow_rate{};
    double recovery_rate{0.4};
    double fire_sale_haircut{0.2};
    double liquidity_facility_coverage{0.0};
    double netting_effectiveness{0.0};
};

struct InstitutionResult {
    std::string id;
    std::string name;
    double direct_loss{};
    double market_loss{};
    double fire_sale_loss{};
    double liquidity_facility_support{};
    double contagion_loss{};
    double remaining_equity{};
    double gross_liquidity_shortfall{};
    double uncovered_liquidity_shortfall{};
    bool defaulted{};
    std::optional<int> failure_round;
};

struct Result {
    std::size_t institution_count{};
    std::size_t defaulted_institutions{};
    double total_system_losses{};
    double total_market_losses{};
    double total_fire_sale_losses{};
    double gross_liquidity_shortfall{};
    double liquidity_facility_support{};
    double netting_benefit{};
    double system_loss_to_assets{};
    double defaulted_asset_share{};
    int contagion_rounds{};
    std::vector<InstitutionResult> institutions;
};

// Exposure convention: exposures[lender][borrower].
Result run_stress_test(const std::vector<Bank>& banks,
                       const std::vector<std::vector<double>>& exposures,
                       const Scenario& scenario);

}  // namespace stable
