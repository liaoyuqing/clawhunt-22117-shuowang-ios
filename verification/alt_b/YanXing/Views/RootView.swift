import SwiftUI
import SwiftData

struct RootView: View {
    var body: some View {
        TabView {
            LedgerListView()
                .tabItem { Label("手账", systemImage: "book.closed") }
            TonightView()
                .tabItem { Label("今夜天象", systemImage: "moon.stars") }
            DraftsView()
                .tabItem { Label("草稿", systemImage: "square.and.pencil") }
        }
    }
}
