#include "stable/engine.hpp"

#include <algorithm>
#include <cmath>
#include <stdexcept>
#include <utility>
#include <unordered_set>

namespace stable {
namespace {
void require_rate(double value, const char* field, double maximum = 1.0) {
    if (!std::isfinite(value) || value < 0.0 || value > maximum) {
        throw std::invalid_argument(std::string(field) + " must be between 0 and " + std::to_string(maximum));
    }
}

void validate(const std::vector<Bank>& banks,
              const std::vector<std::vector<double>>& exposures,
              const Scenario& scenario) {
    if (banks.size() < 2 || banks.size() > 50) {
        throw std::invalid_argument("network must contain between 2 and 50 institutions");
    }
    if (exposures.size() != banks.size()) {
        throw std::invalid_argument("exposure matrix dimension mismatch");
    }
    if (scenario.name.empty()) {
        throw std::invalid_argument("scenario name must not be empty");
    }
    require_rate(scenario.asset_loss_rate, "asset_loss_rate", 0.95);
    require_rate(scenario.funding_outflow_rate, "funding_outflow_rate", 0.95);
    require_rate(scenario.recovery_rate, "recovery_rate");
    require_rate(scenario.fire_sale_haircut, "fire_sale_haircut");

    std::unordered_set<std::string> ids;
    for (std::size_t i = 0; i < banks.size(); ++i) {
        const auto& bank = banks[i];
        if (bank.id.empty() || bank.name.empty() || !ids.insert(bank.id).second) {
            throw std::invalid_argument("bank identifiers and names must be non-empty; ids must be unique");
        }
        if (!std::isfinite(bank.total_assets) || bank.total_assets <= 0.0 ||
            !std::isfinite(bank.equity) || bank.equity <= 0.0 || bank.equity > bank.total_assets ||
            !std::isfinite(bank.liquid_assets) || bank.liquid_assets < 0.0 || bank.liquid_assets > bank.total_assets ||
            !std::isfinite(bank.market_sensitivity) || bank.market_sensitivity < 0.0 || bank.market_sensitivity > 3.0) {
            throw std::invalid_argument("invalid bank balance-sheet values");
        }
        if (exposures[i].size() != banks.size()) {
            throw std::invalid_argument("exposure matrix must be square");
        }
        double outgoing = 0.0;
        for (std::size_t j = 0; j < banks.size(); ++j) {
            const double exposure = exposures[i][j];
            if (!std::isfinite(exposure) || exposure < 0.0 || (i == j && exposure != 0.0)) {
                throw std::invalid_argument("exposures must be finite and non-negative; self-exposures must be zero");
            }
            outgoing += exposure;
        }
        if (outgoing > bank.total_assets + 1e-9) {
            throw std::invalid_argument("interbank exposures cannot exceed lender total assets");
        }
    }
}
}  // namespace

Result run_stress_test(const std::vector<Bank>& banks,
                       const std::vector<std::vector<double>>& exposures,
                       const Scenario& scenario) {
    validate(banks, exposures, scenario);
    const std::size_t count = banks.size();
    std::vector<double> equity(count), direct(count, 0.0), contagion(count, 0.0);
    std::vector<bool> failed(count, false);
    std::vector<std::optional<int>> failure_round(count);
    double total_assets = 0.0;
    double defaulted_assets = 0.0;

    for (std::size_t i = 0; i < count; ++i) {
        const auto& bank = banks[i];
        const double market_loss = bank.total_assets * scenario.asset_loss_rate * bank.market_sensitivity;
        const double funding_outflow = bank.total_assets * scenario.funding_outflow_rate;
        const double shortfall = funding_outflow > bank.liquid_assets ? funding_outflow - bank.liquid_assets : 0.0;
        direct[i] = market_loss + shortfall * scenario.fire_sale_haircut;
        equity[i] = bank.equity - direct[i];
        total_assets += bank.total_assets;
        if (equity[i] <= 1e-12) {
            failed[i] = true;
            failure_round[i] = 0;
            defaulted_assets += bank.total_assets;
        }
    }

    std::vector<std::size_t> wave;
    for (std::size_t i = 0; i < count; ++i) {
        if (failed[i]) wave.push_back(i);
    }
    int rounds = 0;
    while (!wave.empty()) {
        std::vector<std::size_t> next_wave;
        bool round_has_transmission = false;
        for (std::size_t lender = 0; lender < count; ++lender) {
            if (failed[lender]) continue;
            double newly_triggered_loss = 0.0;
            for (const auto borrower : wave) {
                newly_triggered_loss += exposures[lender][borrower] * (1.0 - scenario.recovery_rate);
            }
            if (newly_triggered_loss > 0.0) round_has_transmission = true;
            contagion[lender] += newly_triggered_loss;
            equity[lender] -= newly_triggered_loss;
            if (newly_triggered_loss > 0.0 && equity[lender] <= 1e-12) {
                next_wave.push_back(lender);
            }
        }
        if (round_has_transmission) ++rounds;
        for (const auto index : next_wave) {
            failed[index] = true;
            failure_round[index] = rounds;
            defaulted_assets += banks[index].total_assets;
        }
        wave = std::move(next_wave);
    }

    Result result;
    result.institution_count = count;
    result.total_system_losses = 0.0;
    result.defaulted_asset_share = defaulted_assets / total_assets;
    result.contagion_rounds = rounds;
    for (std::size_t i = 0; i < count; ++i) {
        result.total_system_losses += direct[i] + contagion[i];
        if (failed[i]) ++result.defaulted_institutions;
        result.institutions.push_back({banks[i].id, banks[i].name, direct[i], contagion[i], equity[i], failed[i], failure_round[i]});
    }
    result.system_loss_to_assets = result.total_system_losses / total_assets;
    return result;
}

}  // namespace stable
