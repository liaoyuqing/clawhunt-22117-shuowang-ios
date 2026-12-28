import SwiftUI
import SwiftData

@main
struct YanXingApp: App {
    private let boot = ModelContainerFactory.boot()

    var body: some Scene {
        WindowGroup {
            switch boot {
            case .ready(let container):
                RootView()
                    .modelContainer(container)
            case .recovery(let message):
                RecoveryView(message: message)
            }
        }
    }
}
