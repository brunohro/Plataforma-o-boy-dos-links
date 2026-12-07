function scrollOfferCategories(direcao) {
  const track = document.getElementById('categoriesOffer');
  const larguraCard = 156; // Largura do card (140px) + gap (16px)
  track.scrollBy({
    left: direcao * larguraCard * 2, // Avança 2 cards por clique
    behavior: 'smooth'
  });
}