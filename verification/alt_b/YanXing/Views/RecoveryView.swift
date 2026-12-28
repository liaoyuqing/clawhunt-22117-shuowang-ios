import SwiftUI

struct RecoveryView: View {
    let message: String

    var body: some View {
        VStack(spacing: 16) {
            Image(systemName: "exclamationmark.triangle")
                .font(.largeTitle)
                .foregroundStyle(.orange)
            Text("手账仓库需要处理")
                .font(.title2.bold())
            Text(message)
                .font(.body)
                .multilineTextAlignment(.center)
                .foregroundStyle(.secondary)
            Text("原始数据不会因为启动失败而被删除。")
                .font(.footnote)
                .foregroundStyle(.secondary)
        }
        .padding(32)
    }
}
